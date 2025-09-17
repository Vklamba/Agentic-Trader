# backend/app/services/openai_service.py
import os
import json
from typing import Dict, Any, List, Optional

from dotenv import load_dotenv

# Local services
from . import alpaca_service, marketdata_service, ticker_service

load_dotenv()

# ---------- OpenAI client ----------
try:
    from openai import OpenAI
    _client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
except Exception:
    _client = None

def has_client() -> bool:
    return _client is not None


# ---------- constants / helpers ----------
INDIA_TICK = 0.05  # ₹0.05 min tick

def _round_to_tick(x: Optional[float], tick: float = INDIA_TICK) -> Optional[float]:
    if x is None:
        return None
    steps = round(float(x) / tick)
    return round(steps * tick, 2)

def _ltp_for(sym: Optional[str]) -> Optional[float]:
    if not sym:
        return None
    try:
        data = alpaca_service.latest_price(sym)
        return data.get("price")
    except Exception:
        return None

def _best_bid_ask(sym: Optional[str]) -> Dict[str, Optional[float]]:
    out = {"bid": None, "ask": None}
    if not sym:
        return out
    try:
        book = marketdata_service.get_order_book(sym, levels=1)
        bids = book.get("bids") or []
        asks = book.get("asks") or []
        if bids:
            out["bid"] = float(bids[0][0])
        if asks:
            out["ask"] = float(asks[0][0])
    except Exception:
        pass
    return out

def _resolve_symbol_guess(text: str) -> Optional[str]:
    if not text:
        return None
    # naive last token guess, then route through resolver
    toks = [t.strip().upper() for t in text.replace(",", " ").split()]
    guess = None
    for tok in reversed(toks):
        if tok.isalpha() and 1 <= len(tok) <= 12:
            guess = tok
            break
    return ticker_service.resolve_symbol(guess or "")


# ---------- Tool schema for OpenAI ----------
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "place_trade",
            "description": "Extract a trading instruction or a price query into structured fields.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["buy", "sell"]},
                    "ticker": {"type": "string", "description": "Resolved symbol, e.g. AAPL, MSFT, HPQ."},
                    "quantity": {"type": "integer", "minimum": 1},
                    "order_type": {"type": "string", "enum": ["market", "limit"], "default": "market"},
                    "price": {"type": "number", "description": "Limit price if order_type is limit."},
                    "intraday": {"type": "boolean", "default": False},
                    "stop_loss": {"type": "number"},
                    "target": {"type": "number"},
                    "intent": {"type": "string", "enum": ["trade", "price_query"], "default": "trade"}
                }
            }
        }
    }
]


# ---------- Offline heuristic (no randomness) ----------
def _simple_parse(text: str) -> Dict[str, Any]:
    t = (text or "").lower().replace(",", " ")
    action = "buy" if "buy" in t else ("sell" if "sell" in t else None)
    qty = None
    price = None
    order_type = "market"
    tokens = t.split()
    ticker = _resolve_symbol_guess(text)

    for tok in tokens:
        if tok.isdigit() and not qty:
            qty = int(tok)

    if " at " in t:
        try:
            after = t.split(" at ")[1].split()[0]
            price = float(after.replace("₹", "").replace("$", ""))
            order_type = "limit"
        except Exception:
            price = None

    # intents
    qwords = ["quote", "price of", "best price", "what is", "ltp", "price?"]
    if any(w in t for w in qwords):
        return {"intent": "price_query", "ticker": ticker}

    smalltalk_words = ["hi", "hello", "hey", "what's up", "whats up", "how are you", "good morning", "good evening"]
    if any(w in t for w in smalltalk_words) or len(t.strip()) <= 2:
        return {"intent": "smalltalk"}

    return {
        "action": action,
        "ticker": ticker,
        "quantity": qty,
        "order_type": order_type,
        "price": price,
        "intraday": ("intraday" in t) or ("mis" in t),
        "intent": "trade"
    }


# ---------- Parse with OpenAI (falls back to heuristic) ----------
def parse_trade(user_text: str, history: List[Dict[str, str]]) -> Dict[str, Any]:
    if not _client:
        return _simple_parse(user_text)

    sys = (
        "You are a trading copilot.\n"
        "- If the user asks to buy/sell, extract a TRADE with fields using the function tool.\n"
        "- If the user asks for price/quote/best price, return intent=price_query and ticker via the tool.\n"
        "- If the user greets or smalltalks, DO NOT call the tool; return intent=smalltalk.\n"
        "Do not invent numeric values. Leave fields missing if not provided."
    )

    msgs: List[Dict[str, Any]] = [{"role": "system", "content": sys}]
    if history:
        msgs.extend(history[-6:])
    msgs.append({"role": "user", "content": user_text})

    try:
        r = _client.chat.completions.create(
            model="gpt-4o-mini",
            messages=msgs,
            tools=TOOLS,
            tool_choice="auto",
            temperature=0.1,
        )
        msg = r.choices[0].message

        # tool path
        if getattr(msg, "tool_calls", None):
            args = json.loads(msg.tool_calls[0].function.arguments or "{}")
            # defaults
            if "order_type" not in args:
                args["order_type"] = "market"
            if "intent" not in args:
                args["intent"] = "trade"
            return args

        # non-tool path: maybe smalltalk
        content = (msg.content or "").lower()
        smalltalk_markers = ["hi", "hello", "hey", "what's up", "whats up", "how are you", "good morning", "good evening"]
        if any(w in content or w in (user_text or "").lower() for w in smalltalk_markers):
            return {"intent": "smalltalk"}

        return _simple_parse(user_text)

    except Exception:
        return _simple_parse(user_text)


# ---------- One-question-at-a-time helpers ----------
def missing_fields_in_order(parsed: Dict[str, Any]) -> List[str]:
    """
    Return the list of missing inputs in the order we want to ask.
    Required core fields: action, ticker, quantity, order_type (+ price if limit).
    """
    needed: List[str] = []

    if not parsed.get("action"):
        needed.append("action")
    if not parsed.get("ticker"):
        needed.append("ticker")
    if not (parsed.get("quantity") and isinstance(parsed.get("quantity"), int)):
        needed.append("quantity")
    if not parsed.get("order_type"):
        needed.append("order_type")
    if parsed.get("order_type") == "limit" and parsed.get("price") is None:
        needed.append("price")

    # Optional follow-ups — ask only after core are filled (the router can call again if desired)
    # if all(x not in needed for x in ("action", "ticker", "quantity", "order_type", "price")):
    #     if "intraday" not in parsed:
    #         needed.append("intraday")
    #     # SL/TP are optional; uncomment to enforce asking:
    #     # if parsed.get("stop_loss") is None:
    #     #     needed.append("stop_loss")
    #     # if parsed.get("target") is None:
    #     #     needed.append("target")

    return needed


def next_question(missing_fields: List[str], ticker: Optional[str]) -> str:
    """
    Return a single, concise question for the first missing field.
    Includes LTP/tick-aware hint for price.
    """
    if not missing_fields:
        return "Ready to confirm?"

    first = missing_fields[0]
    sym = ticker_service.resolve_symbol(ticker or "") if ticker else None
    ltp = _ltp_for(sym) if sym else None
    suggested = _round_to_tick(ltp) if ltp is not None else None

    if first == "action":
        return "Do you want to buy or sell?"
    if first == "ticker":
        return "Which stock symbol should I use (e.g., AAPL, MSFT, HPQ)?"
    if first == "quantity":
        return "How many shares?"
    if first == "order_type":
        return "Order type — Market or Limit?"
    if first == "price":
        if ltp is not None:
            return f"What limit price? (LTP {ltp:.2f}, tick ₹{INDIA_TICK:.2f}{', suggested ' + str(suggested) if suggested else ''})"
        return f"What limit price? (tick ₹{INDIA_TICK:.2f})"
    if first == "intraday":
        return "Intraday (square-off today) or delivery?"
    if first == "stop_loss":
        return "Add a stop-loss? If yes, what price?"
    if first == "target":
        return "Add a take-profit target? If yes, what price?"
    return "Could you clarify?"


# ---------- Verify preview ----------
def verify(parsed: Dict[str, Any], latest_price: Optional[float]) -> str:
    action = parsed.get("action")
    ticker = parsed.get("ticker")
    qty = parsed.get("quantity")
    typ = parsed.get("order_type")
    price = parsed.get("price")
    sl = parsed.get("stop_loss")
    tg = parsed.get("target")
    intraday = parsed.get("intraday")
    ltp_txt = f"{latest_price:.2f}" if latest_price is not None else "N/A"

    summary = (
        f"Action: {action}  Ticker: {ticker}  Qty: {qty}  "
        f"Type: {typ}  Price: {price}  LTP: {ltp_txt}  "
        f"SL: {sl}  TP: {tg}  Intraday: {intraday}"
    )

    if not _client:
        # deterministic checks
        checks = [
            f"- {summary}",
            f"- Tick size is ₹{INDIA_TICK:.2f} for limit/SL/TP.",
            "- Confirm order type and any missing SL/TP.",
            "- If limit price is far from LTP, confirm intention.",
        ]
        return "\n".join(checks)

    try:
        r = _client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a cautious trading assistant. Return 3-6 concise bullets."},
                {"role": "user", "content": summary},
            ],
            temperature=0.2,
        )
        return (r.choices[0].message.content or "").strip()
    except Exception:
        checks = [
            f"- {summary}",
            f"- Tick size is ₹{INDIA_TICK:.2f} for limit/SL/TP.",
            "- Confirm order type and any missing SL/TP.",
            "- If limit price is far from LTP, confirm intention.",
        ]
        return "\n".join(checks)


# ---------- Price answers (deterministic) ----------
def answer_price_query(symbol_or_text: str) -> Dict[str, Any]:
    sym = ticker_service.resolve_symbol(symbol_or_text) or _resolve_symbol_guess(symbol_or_text)
    if not sym:
        return {"intent": "price_query", "ticker": None, "text": "Please specify the symbol."}

    ltp = _ltp_for(sym)
    ba = _best_bid_ask(sym)

    latest_txt = f"₹{ltp:.2f}" if ltp is not None else "N/A"
    bid_txt = f"₹{(ba['bid'] or 0):.2f}" if ba["bid"] is not None else "N/A"
    ask_txt = f"₹{(ba['ask'] or 0):.2f}" if ba["ask"] is not None else "N/A"

    answer = f"{sym} LTP {latest_txt} | Best bid {bid_txt} | Best ask {ask_txt}"
    return {
        "intent": "price_query",
        "ticker": sym,
        "latest": ltp,
        "best_bid": ba["bid"],
        "best_ask": ba["ask"],
        "text": answer
    }


# ---------- Smalltalk / clarify ----------
def smalltalk_or_clarify(user_text: str) -> Dict[str, Any]:
    # Friendly deterministic greeting + suggestions
    suggestions = [
        "Price of AAPL",
        "Buy 10 AAPL at market",
        "Buy 20 MSFT at 415",
        "Create watchlist Tech",
        "Add NVDA to watchlist Main",
    ]
    text = "Hey! I can check prices, manage watchlists, or place orders. What would you like to do?"
    low = (user_text or "").strip().lower()
    if low in ("hi", "hello", "hey", "hlo", "yo"):
        text = "Hi! Ask a stock price or say “buy 1 AAPL at market”."
    return {"text": text, "suggestions": suggestions}
