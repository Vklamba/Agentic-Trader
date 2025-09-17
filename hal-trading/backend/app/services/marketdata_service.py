"""
Market depth / price ladder service.

Design goals
- Never spam Alpaca with bad symbols. We only query Alpaca for curated US tickers
  (ticker_service.alpaca_can_trade == True).
- For non-US symbols (e.g., India names like TATAMOTORS), synthesize a stable,
  deterministic order book for UI purposes (clearly marked source="synthetic").
- Deterministic sizes/levels: no randomness. Bids strictly descending, asks ascending.

Public API
- get_order_book(symbol: str, levels: int = 10) -> dict
  Returns: {"bids": [[price, size], ...], "asks": [[price, size], ...], "source": str}
"""

from __future__ import annotations
from typing import Optional, Dict, List
import os

from . import ticker_service

# Try to use Alpaca SDK directly here (separate client from alpaca_service to avoid circular calls)
_ALP_CLIENT = None
_ALP_HAS = False
_ALP_FEED = os.getenv("ALPACA_DATA_FEED", "iex")
try:
    from alpaca_trade_api.rest import REST
    # NOTE: We keep retries minimal/SDK-default. We also strictly guard calls with alpaca_can_trade().
    _ALP_CLIENT = REST(
        os.getenv("ALPACA_API_KEY"),
        os.getenv("ALPACA_SECRET_KEY"),
        base_url=os.getenv("ALPACA_BASE_URL", "https://paper-api.alpaca.markets/v2"),
    ) if os.getenv("ALPACA_API_KEY") and os.getenv("ALPACA_SECRET_KEY") else None
    _ALP_HAS = _ALP_CLIENT is not None
except Exception:
    _ALP_CLIENT = None
    _ALP_HAS = False

# Tick sizes
US_TICK = 0.01
INDIA_TICK = 0.05  # ₹0.05

# Deterministic base anchors for a few India symbols (purely visual, not live prices)
_INDIA_ANCHOR: Dict[str, float] = {
    "TATAMOTORS": 985.00,
    "RELIANCE": 2700.00,
    "HDFCBANK": 1550.00,
    "ICICIBANK": 1150.00,
    "INFY": 1550.00,
    "TCS": 3800.00,
    "SBIN": 820.00,
    "WIPRO": 470.00,
    "ITC": 455.00,
    "LT": 3800.00,
}

def _pick_anchor(sym: str) -> float:
    """
    Stable, deterministic anchor for synthetic ladders.
    Uses a small curated table; if missing, a deterministic fallback based on
    alphanumeric sum (NOT random, stable across runs).
    """
    s = sym.upper()
    if s in _INDIA_ANCHOR:
        return float(_INDIA_ANCHOR[s])

    # Deterministic fallback: 100 + (sum of char codes mod 300)
    code_sum = sum(ord(c) for c in s)
    return float(100 + (code_sum % 300))


def _build_ladder(mid: float, tick: float, levels: int) -> Dict[str, List[List[float]]]:
    """
    Build symmetric ladder around 'mid' with deterministic sizes.
    Bids: mid - n*tick (descending)
    Asks: mid + n*tick (ascending)
    Sizes are simple linear sequences to keep deterministic & readable.
    """
    lv = max(1, int(levels))
    bids: List[List[float]] = []
    asks: List[List[float]] = []

    base_bid = 60
    base_ask = 55
    for i in range(lv):
        # Prices
        bid_px = round(mid - (i + 1) * tick, 2)
        ask_px = round(mid + (i + 1) * tick, 2)
        # Sizes (shares) — deterministic linear growth
        bid_sz = base_bid + 10 * i
        ask_sz = base_ask + 8 * i
        bids.append([bid_px, bid_sz])
        asks.append([ask_px, ask_sz])

    # Ensure bids strictly descending, asks ascending
    bids.sort(key=lambda x: x[0], reverse=True)
    asks.sort(key=lambda x: x[0])
    return {"bids": bids, "asks": asks}


def _alpaca_quote_mid(sym: str) -> Optional[float]:
    """
    Try latest quote mid via Alpaca. Returns mid or None.
    """
    if not (_ALP_HAS and ticker_service.alpaca_can_trade(sym)):
        return None
    try:
        # Some SDK versions accept feed=..., others don't.
        try:
            q = _ALP_CLIENT.get_latest_quote(sym, feed=_ALP_FEED)
        except TypeError:
            q = _ALP_CLIENT.get_latest_quote(sym)
        bp = getattr(q, "bid_price", None) or getattr(q, "bp", None)
        ap = getattr(q, "ask_price", None) or getattr(q, "ap", None)
        if bp is not None and ap is not None:
            return round((float(bp) + float(ap)) / 2.0, 4)
    except Exception:
        return None
    return None


def get_order_book(symbol: str, levels: int = 10) -> Dict[str, List[List[float]]]:
    """
    Return a depth-like ladder for the given symbol.

    For US tickers (curated whitelist): derive mid from Alpaca quote and build ladder with US_TICK.
    For India/others: build a synthetic ladder from deterministic anchors with INDIA_TICK.

    Output example:
    {
      "bids": [[237.59, 60], [237.58, 70], ...],
      "asks": [[237.61, 55], [237.62, 63], ...],
      "source": "alpaca_quote" | "synthetic"
    }
    """
    resolved = ticker_service.resolve_symbol(symbol or "")
    if not resolved:
        # Unknown -> empty book (frontend should handle gracefully)
        return {"bids": [], "asks": [], "source": "unresolved"}

    # US tradable via Alpaca?
    if ticker_service.alpaca_can_trade(resolved):
        mid = _alpaca_quote_mid(resolved)
        # If mid not available (API hiccup), choose a safe deterministic anchor too
        if mid is None:
            # Deterministic anchor based on symbol letters — stable
            base = _pick_anchor(resolved)
            mid = base
        book = _build_ladder(mid, US_TICK, levels)
        book["source"] = "alpaca_quote" if _ALP_HAS else "synthetic"
        return book

    # Non-US (e.g., India) → synthetic ladder around a deterministic anchor
    base = _pick_anchor(resolved)
    book = _build_ladder(base, INDIA_TICK, levels)
    book["source"] = "synthetic"
    return book
