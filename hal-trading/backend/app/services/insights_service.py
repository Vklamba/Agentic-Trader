from __future__ import annotations

from typing import Dict, Any, Optional, List

from . import alpaca_service, marketdata_service, ticker_service

# Keep tick size consistent with the rest of the app
INDIA_TICK = 0.05


def _round_to_tick(px: Optional[float], tick: float = INDIA_TICK) -> Optional[float]:
    if px is None:
        return None
    steps = round(float(px) / tick)
    return round(steps * tick, 2)


def _best_bid_ask_from_book(book: Dict[str, Any]) -> Dict[str, Optional[float]]:
    bids = book.get("bids") or []
    asks = book.get("asks") or []
    best_bid = float(bids[0][0]) if bids else None
    best_ask = float(asks[0][0]) if asks else None
    return {"bid": best_bid, "ask": best_ask}


def _sum_sizes(levels: List[List[float | int]]) -> float:
    """levels: [[price, size], ...] -> sum of size as float"""
    s = 0.0
    for lv in levels:
        if len(lv) >= 2:
            try:
                s += float(lv[1])
            except Exception:
                pass
    return s


def _imbalance(book: Dict[str, Any]) -> Optional[float]:
    """Depth imbalance in [-1, +1]; +ve = bid-heavy (bullish), -ve = ask-heavy (bearish)."""
    bids = book.get("bids") or []
    asks = book.get("asks") or []
    bs = _sum_sizes(bids[:5])
    as_ = _sum_sizes(asks[:5])
    total = bs + as_
    if total <= 0:
        return None
    return round((bs - as_) / total, 4)


def _classify_imbalance(imb: Optional[float]) -> str:
    if imb is None:
        return "neutral"
    if imb >= 0.2:
        return "bullish"
    if imb <= -0.2:
        return "bearish"
    return "neutral"


def _mid(bid: Optional[float], ask: Optional[float]) -> Optional[float]:
    if bid is None or ask is None:
        return None
    return round((float(bid) + float(ask)) / 2.0, 4)


def _suggest_limits(bid: Optional[float], ask: Optional[float]) -> Dict[str, Optional[float]]:
    """
    'Ideal' limit suggestions:
      - buy: a quarter inside the spread from the mid towards bid
      - sell: a quarter inside the spread from the mid towards ask
    Rounded to tick.
    """
    if bid is None or ask is None:
        return {"ideal_buy": None, "ideal_sell": None, "spread": None}
    spread = float(ask) - float(bid)
    if spread <= 0:
        # crossed or equal — use bid/ask directly
        return {
            "ideal_buy": _round_to_tick(bid),
            "ideal_sell": _round_to_tick(ask),
            "spread": round(spread, 4)
        }
    mid = (float(bid) + float(ask)) / 2.0
    quarter = spread * 0.25
    ideal_buy = _round_to_tick(mid - quarter)
    ideal_sell = _round_to_tick(mid + quarter)
    return {"ideal_buy": ideal_buy, "ideal_sell": ideal_sell, "spread": round(spread, 4)}


def analysis_for_symbol(symbol: str, levels: int = 5) -> Dict[str, Any]:
    """
    Deterministic, data-based quick insight for a symbol.
    Returns: {
      ticker, ltp, bid, ask, spread, imbalance, stance, ideal_buy, ideal_sell, summary
    }
    """
    raw = (symbol or "").upper()
    sym = ticker_service.resolve_symbol(raw) or raw

    # Latest price (robust helper in alpaca_service handles fallback/mid if needed)
    px = alpaca_service.latest_price(sym)
    ltp = px.get("price")
    price_source = px.get("source")

    # Order book
    book = marketdata_service.get_order_book(sym, levels=levels)
    ba = _best_bid_ask_from_book(book)
    bid, ask = ba["bid"], ba["ask"]

    # Spread & imbalance
    limits = _suggest_limits(bid, ask)
    imb = _imbalance(book)
    stance = _classify_imbalance(imb)

    summary = []
    summary.append(f"{sym} — LTP: {ltp if ltp is not None else 'N/A'} (source: {price_source})")
    if bid is not None and ask is not None:
        summary.append(f"Best Bid/Ask: {bid} / {ask} (spread {limits['spread']})")
    else:
        summary.append("Best Bid/Ask: N/A")
    if imb is not None:
        summary.append(f"Depth imbalance: {imb:+.2f} → {stance}")
    else:
        summary.append("Depth imbalance: N/A")
    if limits["ideal_buy"] is not None or limits["ideal_sell"] is not None:
        summary.append(f"Ideal buy {limits['ideal_buy']} | Ideal sell {limits['ideal_sell']} (rounded to ₹{INDIA_TICK:.2f})")

    return {
        "ticker": sym,
        "ltp": ltp,
        "price_source": price_source,
        "bid": bid,
        "ask": ask,
        "spread": limits["spread"],
        "imbalance": imb,
        "stance": stance,
        "ideal_buy": limits["ideal_buy"],
        "ideal_sell": limits["ideal_sell"],
        "summary": " | ".join(summary),
        "book": book,  # include raw top levels for UI if needed
    }


def suggest_limit(symbol: str, side: str) -> Optional[float]:
    """
    Returns a suggested limit price for 'buy' or 'sell', rounded to tick.
    """
    sym = ticker_service.resolve_symbol(symbol) or symbol
    book = marketdata_service.get_order_book(sym, levels=1)
    ba = _best_bid_ask_from_book(book)
    limits = _suggest_limits(ba["bid"], ba["ask"])
    if side == "buy":
        return limits["ideal_buy"]
    if side == "sell":
        return limits["ideal_sell"]
    return None
