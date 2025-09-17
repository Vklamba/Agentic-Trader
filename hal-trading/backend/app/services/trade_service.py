# backend/app/services/trade_service.py
from __future__ import annotations

from typing import Dict, Any, List, Optional

from . import alpaca_service, validation, memory, ticker_service


INDIA_TICK = 0.05


def preview_trade(parsed: Dict[str, Any], max_deviation_pct: float = 20.0) -> Dict[str, Any]:
    """
    Build a risk/preview object for the UI (no side-effects).
    """
    tck = parsed.get("ticker")
    sym = ticker_service.resolve_symbol(tck) if tck else None
    ltp = alpaca_service.latest_price(sym).get("price") if sym else None

    checks: List[str] = []

    # Tick validations for price-like fields
    for name in ("price", "stop_loss", "target"):
        val = parsed.get(name)
        ok, msg = validation.validate_tick(val, INDIA_TICK)
        if not ok:
            checks.append(msg)

    # Limit deviation vs LTP
    if parsed.get("order_type") == "limit" and parsed.get("price") is not None and ltp is not None:
        ok, msg, dev = validation.deviation_ok(parsed["price"], ltp, max_deviation_pct)
        if not ok:
            checks.append(msg)

    return {
        "latest_price": ltp,
        "risk_checks": checks,
        "ok_to_place": len(checks) == 0,
    }


def place_and_record_trade(user_id: str, parsed: Dict[str, Any]) -> Dict[str, Any]:
    """
    Places the order through alpaca_service, then records into memory (portfolio, cash, trade history).
    Returns a summary payload ready for the API response.
    """
    # Submit to broker (or mock)
    result = alpaca_service.place_order(parsed)
    if not result.get("ok"):
        return {"status": "error", "error": result.get("error")}

    # Compute filled and apply to memory
    tkr = (parsed.get("ticker") or "").upper()
    filled = result.get("filled_price") or parsed.get("price") or alpaca_service.latest_price(tkr).get("price") or 0.0
    qty = int(parsed.get("quantity") or 0)
    side = parsed.get("action")
    qty_delta = qty if side == "buy" else -qty

    # Portfolio & cash updates
    memory.memory.apply_trade_to_portfolio(user_id, tkr, qty_delta, filled)
    notional = float(filled) * qty
    memory.memory.update_cash(user_id, -notional if side == "buy" else notional)

    # Record extended trade
    trade_record = {
        "action": side,
        "ticker": tkr,
        "quantity": qty,
        "order_type": parsed.get("order_type"),
        "price_requested": parsed.get("price"),
        "filled_price": filled,
        "stop_loss": parsed.get("stop_loss"),
        "target": parsed.get("target"),
        "intraday": parsed.get("intraday"),
        "alpaca_order": result.get("id"),
    }
    memory.memory.add_trade(user_id, trade_record)

    return {
        "status": "ok",
        "alpaca": result,
        "filled_price": filled,
        "trade_record": trade_record,
    }


def sync_memory_from_alpaca(user_id: str) -> Dict[str, Any]:
    """
    Optional: When Alpaca client is live, mirror live cash & positions into memory.
    Safe no-op in mock mode.
    """
    if not alpaca_service.has_client():
        # nothing to sync; keep memory values
        return portfolio_snapshot(user_id, prefer_live=False)

    # Pull account & positions
    acc = alpaca_service.get_account()
    positions = alpaca_service.get_positions()

    # Update memory cash
    try:
        memory.memory._cash[user_id] = float(acc.get("cash", memory.memory.get_cash(user_id)))
    except Exception:
        pass

    # Build new portfolio map
    new_pf: Dict[str, Any] = {}
    for p in positions or []:
        try:
            sym = (p.get("symbol") or "").upper()
            qty = int(float(p.get("qty") or 0))
            avg = float(p.get("avg_entry_price") or 0.0) if p.get("avg_entry_price") is not None else None
            if sym and qty > 0:
                new_pf[sym] = {"qty": qty, "avg_cost": avg}
        except Exception:
            continue

    # Replace in-memory portfolio (ephemeral store)
    memory.memory._portfolio[user_id] = new_pf

    return portfolio_snapshot(user_id, prefer_live=True)


def portfolio_snapshot(user_id: str, prefer_live: bool = True) -> Dict[str, Any]:
    """
    Returns a consistent enriched portfolio payload:
    {
      cash, total_unrealized, total_equity, positions: {
        TICKER: {qty, avg_cost, latest, unrealized, pct}
      }
    }
    If prefer_live and Alpaca client is present, latest prices still use our
    robust latest_price() helper (handles fallback).
    """
    pf = memory.memory.portfolio(user_id)
    enriched = {}
    total_unreal = 0.0

    for sym, pos in pf.items():
        lp = alpaca_service.latest_price(sym).get("price")
        avg = pos.get("avg_cost")
        unreal = None
        pct = None
        if lp is not None and avg:
            unreal = round((lp - float(avg)) * int(pos["qty"]), 2)
            pct = round(((lp / float(avg)) - 1) * 100, 2)
            total_unreal += unreal or 0.0
        enriched[sym] = {
            "qty": pos["qty"],
            "avg_cost": avg,
            "latest": lp,
            "unrealized": unreal,
            "pct": pct
        }

    cash = memory.memory.get_cash(user_id)
    total_equity = round(cash + sum((v.get("latest") or 0.0) * (v.get("qty") or 0) for v in enriched.values()), 2)

    return {
        "cash": cash,
        "total_unrealized": round(total_unreal, 2),
        "total_equity": total_equity,
        "positions": enriched,
    }
