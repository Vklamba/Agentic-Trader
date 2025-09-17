# backend/app/api/routes.py
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Body
from typing import Dict, Any, List, Optional
import uuid
import time

from ..models.schemas import (
    TradeCommand,
    TradeResponse,
    ParsedTrade,
    WatchlistCreate,
    WatchlistRename,
    WatchlistAddSymbol,
    WatchlistRemoveSymbol,
    ChatCommand,
    ChatResponse,
)
from ..services import (
    memory,
    alpaca_service,
    marketdata_service,
    openai_service,
    ticker_service,
    validation,
    insights_service,   # NEW: market insight
    trade_service,     # NEW: centralized preview/place/sync helpers
)

router = APIRouter()
mem = memory.memory

# --- Limits / config ---
MAX_QTY = 1_000_000
MAX_DEVIATION_PCT = 20.0
INDIA_TICK = 0.05  # ₹ 0.05


# ---------- Session bootstrap ----------
@router.get("/session/bootstrap")
def bootstrap_session(existing_user_id: Optional[str] = None):
    """
    Returns a stable user_id (reuses if provided), initializes local store.
    """
    user_id = (existing_user_id or "").strip()
    if not user_id:
        user_id = f"user_{uuid.uuid4().hex[:12]}"
    mem.init_user(user_id)
    # prime a small context
    mem.set_context(user_id, {"last_intent": None, "last_symbol": None, "last_trade": None})
    return {"user_id": user_id}


# ---------- Status / modes ----------
@router.get("/status")
def status():
    # Account snapshot if available (safe + non-fatal)
    acct: Dict[str, Any] = {}
    try:
        acct = alpaca_service.get_account()
    except Exception:
        acct = {}

    return {
        "alpaca_mode": "live" if alpaca_service.has_client() else "mock",
        "openai_mode": "live" if openai_service.has_client() else "mock",
        "account": acct or None,
        "server_time": int(time.time()),
    }


# ---------- Chat history + trade history ----------
@router.get("/history/{user_id}")
def get_history(user_id: str):
    return {
        "user_id": user_id,
        "chat": mem.history(user_id),
        "trades": mem.trade_history(user_id),
    }

# --- Trades only (thin wrapper) ---
@router.get("/trades/{user_id}")
def trades_only(user_id: str):
    return {"user_id": user_id, "trades": mem.trade_history(user_id)}

# ---------- Market insight (depth + suggested limits + stance) ----------
@router.get("/insight")
def insight(ticker: str = Query(..., description="Symbol or alias, e.g. HPQ, AAPL, TATAMOTORS"), levels: int = 5):
    sym = ticker_service.resolve_symbol(ticker) or (ticker or "").upper()
    if not sym:
        raise HTTPException(status_code=404, detail="Symbol not found")
    try:
        data = insights_service.analysis_for_symbol(sym, levels=levels)
        return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Insight failed: {e}")


# ---------- Market depth ----------
@router.get("/depth")
def depth(ticker: str = Query(..., description="Symbol, e.g. TATAMOTORS or AAPL"), levels: int = 10):
    resolved = ticker_service.resolve_symbol(ticker)
    if not resolved:
        raise HTTPException(status_code=404, detail="Symbol not found")
    book = marketdata_service.get_order_book(resolved, levels=levels)
    return {"ticker": resolved, "book": book}


# ---------- Latest price ----------
@router.get("/price")
def price(ticker: str):
    resolved = ticker_service.resolve_symbol(ticker)
    if not resolved:
        raise HTTPException(status_code=404, detail="Symbol not found")
    data = alpaca_service.latest_price(resolved)
    return {
        "ticker": data.get("ticker"),
        "price": data.get("price"),
        "source": data.get("source"),
        "mock": data.get("mock", False),
    }


# ---------- Alpaca primitives ----------
@router.get("/account")
def account():
    return alpaca_service.get_account()

@router.get("/orders")
def orders(status: str = "all", limit: int = 50):
    return alpaca_service.list_orders(status=status, limit=limit)

@router.delete("/orders/{order_id}")
def cancel_order(order_id: str):
    return alpaca_service.cancel_order(order_id)

@router.get("/positions")
def positions():
    return alpaca_service.get_positions()


# ---------- Local (Memory) Watchlists ----------
@router.get("/watchlists/{user_id}")
def list_watchlists(user_id: str):
    return {"user_id": user_id, "watchlists": mem.get_watchlists(user_id)}

@router.post("/watchlists/{user_id}")
def create_watchlist(user_id: str, body: WatchlistCreate):
    # make both local + alpaca (if available)
    alpaca_wl = alpaca_service.create_watchlist(body.name, [])
    alpaca_id = alpaca_wl.get("id") if isinstance(alpaca_wl, dict) else None
    wl = mem.create_watchlist(user_id, body.name, alpaca_id)
    return {"ok": True, "watchlist": wl, "alpaca": alpaca_wl}

@router.put("/watchlists/{user_id}/rename")
def rename_watchlist(user_id: str, body: WatchlistRename):
    wl = mem.rename_watchlist(user_id, body.watchlist_id, body.new_name)
    alpaca_id = wl.get("alpaca_id")
    alpaca_wl = None
    if alpaca_id:
        alpaca_wl = alpaca_service.update_watchlist(alpaca_id, body.new_name, wl["symbols"])
    return {"ok": True, "watchlist": wl, "alpaca": alpaca_wl}

@router.post("/watchlists/{user_id}/add")
def add_symbol(user_id: str, body: WatchlistAddSymbol):
    sym = ticker_service.resolve_symbol(body.symbol)
    if not sym:
        # suggest closest known if available
        suggestion = ticker_service.suggest(body.symbol)
        raise HTTPException(status_code=404, detail=f"Symbol not found. Did you mean: {suggestion or 'N/A'}")
    wl = mem.add_symbol_to_watchlist(user_id, body.watchlist_id, sym)
    alpaca_id = wl.get("alpaca_id")
    alpaca_wl = None
    if alpaca_id:
        alpaca_wl = alpaca_service.update_watchlist(alpaca_id, wl["name"], wl["symbols"])
    return {"ok": True, "watchlist": wl, "alpaca": alpaca_wl}

@router.post("/watchlists/{user_id}/remove")
def remove_symbol(user_id: str, body: WatchlistRemoveSymbol):
    wl = mem.remove_symbol_from_watchlist(user_id, body.watchlist_id, body.symbol)
    alpaca_id = wl.get("alpaca_id")
    alpaca_wl = None
    if alpaca_id:
        alpaca_wl = alpaca_service.update_watchlist(alpaca_id, wl["name"], wl["symbols"])
    return {"ok": True, "watchlist": wl, "alpaca": alpaca_wl}


# ---------- Alpaca Watchlists (direct) ----------
@router.get("/alpaca/watchlists")
def alpaca_watchlists():
    return alpaca_service.get_watchlists()

@router.get("/alpaca/watchlists/{watchlist_id}")
def alpaca_watchlist(watchlist_id: str):
    return alpaca_service.get_watchlist(watchlist_id)

@router.post("/alpaca/watchlists")
def alpaca_create_watchlist(name: str, symbols: List[str] = Body(default=[])):
    return alpaca_service.create_watchlist(name, symbols)

@router.put("/alpaca/watchlists/{watchlist_id}")
def alpaca_update_watchlist(watchlist_id: str, name: str, symbols: List[str] = Body(default=[])):
    return alpaca_service.update_watchlist(watchlist_id, name, symbols)

@router.delete("/alpaca/watchlists/{watchlist_id}")
def alpaca_delete_watchlist(watchlist_id: str):
    return alpaca_service.delete_watchlist(watchlist_id)


# ---------- Portfolio ----------
@router.get("/portfolio/{user_id}")
def portfolio(user_id: str, include_broker: bool = True):
    pf = mem.portfolio(user_id)
    enriched = {}
    total_unreal = 0.0
    for sym, pos in pf.items():
        lp = alpaca_service.latest_price(sym).get("price")
        avg = pos.get("avg_cost")
        unreal = None
        pct = None
        if lp is not None and avg:
            unreal = round((lp - avg) * pos["qty"], 2)
            pct = round(((lp / avg) - 1) * 100, 2)
            total_unreal += unreal or 0.0
        enriched[sym] = {"qty": pos["qty"], "avg_cost": avg, "latest": lp, "unrealized": unreal, "pct": pct}

    overall = {
        "cash": mem.get_cash(user_id),
        "total_unrealized": round(total_unreal, 2),
        "total_equity": round(mem.get_cash(user_id) + sum((v.get("latest") or 0.0) * (v.get("qty") or 0) for _, v in enriched.items()), 2)
    }

    out: Dict[str, Any] = {"user_id": user_id, "portfolio": enriched, "overall": overall}
    if include_broker and alpaca_service.has_client():
        try:
            out["broker_positions"] = alpaca_service.get_positions()  # now safe, returns [] on failure
        except Exception:
            out["broker_positions"] = []
        try:
            out["broker_account"] = alpaca_service.get_account()
        except Exception:
            out["broker_account"] = None
    return out



@router.post("/portfolio/{user_id}/sync")
def portfolio_sync(user_id: str):
    """
    Pulls live cash & positions from Alpaca (if live), mirrors into memory, and returns a fresh snapshot.
    Safe no-op in mock mode.
    """
    snap = trade_service.sync_memory_from_alpaca(user_id)
    return {
        "user_id": user_id,
        "portfolio": snap.get("positions"),
        "overall": {
            "cash": snap.get("cash"),
            "total_unrealized": snap.get("total_unrealized"),
            "total_equity": snap.get("total_equity"),
        },
    }


# ---------- AI Chat endpoint (friendly assistant wrapper) ----------
@router.post("/chat", response_model=ChatResponse)
def chat(cmd: ChatCommand):
    user_id = cmd.user_id
    text = (cmd.message or "").strip()
    if not text:
        return ChatResponse(
            type="smalltalk",
            text="Hey! Ask me a stock price or say 'Buy 10 AAPL at market' to place a trade."
        )

    mem.add_user_message(user_id, text)

    # parse intent (trade / price_query / smalltalk)
    parsed = openai_service.parse_trade(text, mem.history(user_id))

    # Utilize memory to carry-over last ticker if needed
    ctx = mem.get_context(user_id) or {}
    last_symbol = ctx.get("last_symbol")

    # --- smalltalk / clarify ---
    if parsed.get("intent") == "smalltalk":
        msg = openai_service.smalltalk_or_clarify(text)
        mem.add_assistant_message(user_id, msg["text"])
        return ChatResponse(type="smalltalk", text=msg["text"], suggestions=msg.get("suggestions"))

    # --- price query ---
    if parsed.get("intent") == "price_query":
        sym = parsed.get("ticker") or last_symbol
        if not sym:
            # ask for symbol (one question)
            q = "Which stock symbol should I use (e.g., AAPL, MSFT, HPQ)?"
            mem.add_assistant_message(user_id, q)
            return ChatResponse(type="need_input", question=q)

        # resolve + answer
        sym_resolved = ticker_service.resolve_symbol(sym)
        if not sym_resolved:
            alt = ticker_service.suggest(sym)
            q = f"Symbol '{sym}' not recognized. Did you mean {alt or 'AAPL'}?"
            mem.add_assistant_message(user_id, q)
            return ChatResponse(type="need_input", question=q)

        # store last symbol for "buy 1" follow-ups
        ctx["last_symbol"] = sym_resolved
        ctx["last_intent"] = "price_query"
        mem.set_context(user_id, ctx)

        # deterministic answer + top-of-book for UI
        answer = openai_service.answer_price_query(sym_resolved)
        depth_data = marketdata_service.get_order_book(sym_resolved, levels=1)
        mem.add_assistant_message(user_id, answer["text"])
        return ChatResponse(
            type="price_answer",
            text=answer["text"],
            ticker=sym_resolved,
            latest=answer["latest"],
            best_bid=answer["best_bid"],
            best_ask=answer["best_ask"],
            depth=depth_data,
        )

    # --- trade flow (one-question-at-a-time) ---
    # backfill ticker from context if missing ("buy 1" after asking price)
    if not parsed.get("ticker") and last_symbol:
        parsed["ticker"] = last_symbol

    # resolve ticker
    if parsed.get("ticker"):
        parsed["ticker"] = ticker_service.resolve_symbol(parsed["ticker"])

    # compute missing fields (one at a time)
    missing = openai_service.missing_fields_in_order(parsed)
    if missing and not cmd.confirm:
        # ask exactly one question
        question = openai_service.next_question(missing, parsed.get("ticker"))
        mem.add_assistant_message(user_id, question)
        return ChatResponse(type="need_input", question=question, parsed=parsed)

    # validation
    if parsed.get("quantity") and parsed["quantity"] > MAX_QTY:
        raise HTTPException(status_code=400, detail=f"Quantity exceeds limit ({MAX_QTY}).")

    lp = alpaca_service.latest_price(parsed["ticker"]).get("price") if parsed.get("ticker") else None

    # tick-size validation
    for field_name in ("price", "stop_loss", "target"):
        val = parsed.get(field_name)
        if val is not None:
            ok, msg = validation.validate_tick(val, INDIA_TICK)
            if not ok:
                raise HTTPException(status_code=400, detail=msg)

    # deviation preview
    if parsed.get("order_type") == "limit" and parsed.get("price") and lp:
        dev = abs(parsed["price"] - lp) / lp * 100.0
        if dev > MAX_DEVIATION_PCT and not cmd.confirm:
            risk = f"Limit deviates {dev:.1f}% from market. Edit price or confirm explicitly."
            mem.add_assistant_message(user_id, risk)
            return ChatResponse(
                type="trade_preview",
                parsed={**parsed, "latest_price": lp},
                risk_check=risk
            )

    # preview (first) if not confirm
    if not cmd.confirm:
        verify_text = openai_service.verify(parsed, lp)
        mem.add_assistant_message(user_id, verify_text)
        # update context
        ctx["last_symbol"] = parsed.get("ticker")
        ctx["last_intent"] = "trade"
        ctx["last_trade"] = parsed
        mem.set_context(user_id, ctx)
        # include depth for UI place-order drawer
        depth_data = marketdata_service.get_order_book(parsed.get("ticker"), levels=1) if parsed.get("ticker") else {}
        return ChatResponse(
            type="trade_preview",
            parsed={**parsed, "latest_price": lp},
            verification=verify_text,
            depth=depth_data
        )

    # CONFIRM -> place via trade_service (records + memory cash/pos update)
    result = trade_service.place_and_record_trade(user_id, parsed)
    if result.get("status") != "ok":
        err = result.get("error", "Order placement failed")
        mem.add_assistant_message(user_id, f"Trade failed: {err}")
        raise HTTPException(status_code=400, detail=err)

    mem.add_assistant_message(
        user_id,
        f"Executed {parsed['action']} {parsed['quantity']} {parsed['ticker']} @ {result.get('filled_price')}"
    )

    # return ok + updated portfolio snapshot
    snap = trade_service.portfolio_snapshot(user_id, prefer_live=True)
    return ChatResponse(
        type="trade_ok",
        parsed=parsed,
        alpaca=result.get("alpaca"),
        portfolio={
            "positions": snap.get("positions"),
            "overall": {
                "cash": snap.get("cash"),
                "total_unrealized": snap.get("total_unrealized"),
                "total_equity": snap.get("total_equity"),
            },
        },
    )


# ---------- Legacy trade endpoint (kept for compatibility) ----------
@router.post("/trade", response_model=TradeResponse)
def trade(cmd: TradeCommand):
    """
    If your frontend calls this directly for trade-only text, it behaves similar
    to /chat but returns the old TradeResponse shape.
    """
    mem.add_user_message(cmd.user_id, cmd.message)

    parsed_dict = openai_service.parse_trade(cmd.message, mem.history(cmd.user_id))
    parsed = ParsedTrade(**parsed_dict)

    # carry-over ticker
    ctx = mem.get_context(cmd.user_id) or {}
    if not parsed.ticker and ctx.get("last_symbol"):
        parsed.ticker = ctx["last_symbol"]

    if parsed.ticker:
        parsed.ticker = ticker_service.resolve_symbol(parsed.ticker)

    # ask for missing fields (one-at-a-time)
    missing = openai_service.missing_fields_in_order(parsed.model_dump())
    if missing and not cmd.confirm:
        q = openai_service.next_question(missing, parsed.ticker)
        mem.add_assistant_message(cmd.user_id, q)
        return {
            "status": "need_input",
            "parsed": parsed.model_dump(),
            "verification": q,
            "portfolio": mem.portfolio(cmd.user_id)
        }

    if parsed.quantity and parsed.quantity > MAX_QTY:
        raise HTTPException(status_code=400, detail=f"Quantity exceeds limit ({MAX_QTY}).")

    lp = alpaca_service.latest_price(parsed.ticker).get("price") if parsed.ticker else None

    for field_name in ("price", "stop_loss", "target"):
        val = getattr(parsed, field_name, None)
        if val is not None:
            ok, msg = validation.validate_tick(val, INDIA_TICK)
            if not ok:
                raise HTTPException(status_code=400, detail=msg)

    if parsed.order_type == "limit" and parsed.price and lp:
        dev = abs(parsed.price - lp) / lp * 100.0
        if dev > MAX_DEVIATION_PCT and not cmd.confirm:
            return {
                "status": "preview",
                "parsed": {**parsed.model_dump(), "latest_price": lp},
                "risk_check": f"Limit deviates {dev:.1f}% from market. Edit price or confirm explicitly.",
                "portfolio": mem.portfolio(cmd.user_id)
            }

    if not cmd.confirm:
        text = openai_service.verify(parsed.model_dump(), lp)
        mem.add_assistant_message(cmd.user_id, text)
        # update context for follow-ups
        ctx["last_symbol"] = parsed.ticker
        ctx["last_intent"] = "trade"
        ctx["last_trade"] = parsed.model_dump()
        mem.set_context(cmd.user_id, ctx)
        return {
            "status": "preview",
            "parsed": {**parsed.model_dump(), "latest_price": lp},
            "verification": text,
            "portfolio": mem.portfolio(cmd.user_id)
        }

    result = trade_service.place_and_record_trade(cmd.user_id, parsed.model_dump())
    if result.get("status") != "ok":
        err = result.get("error", "Order placement failed")
        mem.add_assistant_message(cmd.user_id, f"Trade failed: {err}")
        raise HTTPException(status_code=400, detail=err)

    return {
        "status": "ok",
        "parsed": parsed.model_dump(),
        "alpaca": result.get("alpaca"),
        "portfolio": mem.portfolio(cmd.user_id)
    }
