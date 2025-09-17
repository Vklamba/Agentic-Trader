# backend/app/services/ticker_service.py
"""
Symbol resolution + guardrails.

Goals
- Handle multi-name / fuzzy inputs: e.g., "tata motor", "google", "hp", "micro".
- Map brand/common names to real tickers.
- Keep Alpaca calls quiet by only allowing a curated set of US tickers for live lookups.
- Provide suggestions when we can't resolve confidently.

Key APIs
- resolve_symbol(text: str) -> Optional[str]
- alpaca_can_trade(sym: str) -> bool
- suggest_symbols(query: str, k: int = 5) -> list[str]
"""

from __future__ import annotations
from typing import Optional, List, Dict
import re
from difflib import get_close_matches

# ---------------- Normalization ----------------
def _norm(s: str) -> str:
    """Uppercase, remove non-alphanumerics (spaces, dots, dashes, etc.)."""
    s = (s or "").upper()
    return re.sub(r"[^A-Z0-9]", "", s)


# ---------------- Canonical maps ----------------
# Popular US tickers we explicitly allow for Alpaca data/trading.
US_WHITELIST: set[str] = {
    "AAPL", "MSFT", "GOOG", "GOOGL", "AMZN", "META", "TSLA", "NVDA", "NFLX", "AMD",
    "INTC", "IBM", "ORCL", "HPQ", "CRM", "ADBE", "AVGO", "CSCO", "QCOM", "PYPL",
    "BA", "CAT", "KO", "PEP", "WMT", "COST", "V", "MA", "JNJ", "PFE", "MRK",
    "T", "VZ", "DIS", "NKE", "XOM", "CVX", "SPY", "QQQ", "IWM", "TLT"
}

# Common US brand-name -> ticker aliases
US_ALIAS: Dict[str, str] = {
    "APPLE": "AAPL",
    "IPHONE": "AAPL",
    "APPL": "AAPL",

    "MICROSOFT": "MSFT",
    "MSFTD": "MSFT",      # user typos we saw in logs
    "MICRO": "MSFT",      # short brand reference -> MSFT
    "MSF": "MSFT",        # typo we saw

    "ALPHABET": "GOOGL",
    "GOOGLE": "GOOGL",
    "GOO": "GOOGL",       # typo we saw
    "GOOGLEL": "GOOGL",

    "FACEBOOK": "META",
    "INSTAGRAM": "META",
    "WHATSAPP": "META",

    "TESLA": "TSLA",
    "ELON": "TSLA",

    "HP": "HPQ",          # HP Inc. ticker is HPQ
    "HEWLETTPACKARD": "HPQ",
    "HEWLETT": "HPQ",

    "NVIDIA": "NVDA",
    "NVDIA": "NVDA",

    "AMAZON": "AMZN",
    "AWS": "AMZN",

    "ADOBE": "ADBE",
    "SALESFORCE": "CRM",
    "ORACLE": "ORCL",
    "INTEL": "INTC",
    "ADVANCEDMICRODEVICES": "AMD",
    "CISCO": "CSCO",
    "QUALCOMM": "QCOM",
}

# Popular India NSE/BSE names (for UI/depth demo; Alpaca cannot trade these)
INDIA_CANONICAL: set[str] = {
    "TATAMOTORS", "RELIANCE", "HDFCBANK", "ICICIBANK", "INFY", "WIPRO", "TCS",
    "SBIN", "ITC", "BAJFINANCE", "LT", "ADANIPORTS", "ADANIENT", "MARUTI",
    "HINDUNILVR", "ASIANPAINT", "AXISBANK", "ULTRACEMCO", "SUNPHARMA", "KOTAKBANK"
}

# India brand/name -> symbol aliases
INDIA_ALIAS: Dict[str, str] = {
    "TATA": "TATAMOTORS",
    "TATAMOTOR": "TATAMOTORS",
    "TATAMOTER": "TATAMOTORS",
    "TATAMOTORS": "TATAMOTORS",
    "RELIANCEINDUSTRIES": "RELIANCE",
    "RELIANCEIND": "RELIANCE",
    "HDFC": "HDFCBANK",
    "ICICI": "ICICIBANK",
    "INFOSYS": "INFY",
    "WIPRO": "WIPRO",
    "TATACONSULTANCY": "TCS",
    "TCS": "TCS",
    "STATEBANKOFINDIA": "SBIN",
    "SBI": "SBIN",
    "LARSENTOURBO": "LT",
    "LNT": "LT",
    "ASIANPAINTS": "ASIANPAINT",
    "KOTAK": "KOTAKBANK",
}

# Build lookups (normalized keys)
_ALIAS_ALL: Dict[str, str] = {}
for k, v in {**US_ALIAS, **INDIA_ALIAS}.items():
    _ALIAS_ALL[_norm(k)] = v

# Candidate list for suggestions
_SUGGEST_KEYS: List[str] = sorted(set(list(US_WHITELIST) + list(US_ALIAS.keys()) + list(INDIA_CANONICAL) + list(INDIA_ALIAS.keys())))


# ---------------- Public API ----------------
def resolve_symbol(text: Optional[str]) -> Optional[str]:
    """
    Best-effort resolver:
      1) Normalize, try alias maps (US/India).
      2) If already a canonical in our sets, return as-is.
      3) Reject unknown junk (prevents Alpaca spam with 'MICRO', 'ACW', etc).
         - We only allow US ticker if it's in US_WHITELIST.
         - India symbols can pass through (used by our non-Alpaca depth).
    """
    if not text:
        return None

    raw = text.strip()
    if not raw:
        return None

    key = _norm(raw)

    # Aliases first
    if key in _ALIAS_ALL:
        return _ALIAS_ALL[key]

    # Already canonical US?
    if key in US_WHITELIST:
        return key

    # Already canonical India?
    if key in INDIA_CANONICAL:
        return key

    # Special-case: pure ticker typed correctly like "GOOGL" or "HPQ"
    if key.isalpha() and len(key) <= 5:
        # Be conservative: only allow if in whitelist to avoid noisy Alpaca calls
        if key in US_WHITELIST:
            return key
        # Not recognized -> return None so callers can ask user to clarify instead of spamming APIs
        return None

    # India names sometimes come with spaces, e.g., "Tata Motors"
    # Try removing spaces and re-check alias
    squeezed = _norm(raw.replace(" ", ""))
    if squeezed in _ALIAS_ALL:
        return _ALIAS_ALL[squeezed]
    if squeezed in INDIA_CANONICAL:
        return squeezed
    if squeezed in US_WHITELIST:
        return squeezed

    # Could not resolve
    return None


def alpaca_can_trade(sym: Optional[str]) -> bool:
    """
    Only allow curated US tickers to go through Alpaca data/trading layer.
    Prevents repeated 429 / retry logs for junk/non-US symbols.
    """
    if not sym:
        return False
    s = sym.upper()
    return s in US_WHITELIST


def suggest_symbols(query: str, k: int = 5) -> List[str]:
    """
    Provide friendly suggestions for mistyped or generic inputs.
    Returns canonical symbols (US tickers or India symbols).
    """
    q = _norm(query or "")
    if not q:
        return []

    # Try close matches on the suggestion keys (brand names + canonical symbols)
    matches = get_close_matches(q, [_norm(x) for x in _SUGGEST_KEYS], n=k, cutoff=0.6)

    out: List[str] = []
    for m in matches:
        # Resolve normalized suggestion back to a canonical symbol
        # First check alias map
        if m in _ALIAS_ALL:
            can = _ALIAS_ALL[m]
            if can not in out:
                out.append(can)
            continue
        # Else, check if it's already canonical
        if m in US_WHITELIST or m in INDIA_CANONICAL:
            if m not in out:
                out.append(m)

    return out
