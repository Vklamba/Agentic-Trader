# backend/app/services/alpaca_service.py
import os
from dotenv import load_dotenv
from typing import Dict, Any, List, Optional

from . import ticker_service  # symbol resolver & alpaca_can_trade
load_dotenv()

ALPACA_KEY = os.getenv("ALPACA_API_KEY")
ALPACA_SECRET = os.getenv("ALPACA_SECRET_KEY")
ALPACA_BASE = os.getenv("ALPACA_BASE_URL", "https://paper-api.alpaca.markets/v2")
ALPACA_DATA_FEED = os.getenv("ALPACA_DATA_FEED", "iex")  # 'iex' works with paper
ALPACA_FORCE_MOCK = os.getenv("ALPACA_FORCE_MOCK", "0").strip() == "1"

_client = None
_has = False
try:
    from alpaca_trade_api.rest import REST, TimeFrame
    try:
        _client = REST(ALPACA_KEY, ALPACA_SECRET, base_url=ALPACA_BASE, retry=False) if ALPACA_KEY and ALPACA_SECRET else None
    except TypeError:
        _client = REST(ALPACA_KEY, ALPACA_SECRET, base_url=ALPACA_BASE) if ALPACA_KEY and ALPACA_SECRET else None
    _has = (_client is not None) and (not ALPACA_FORCE_MOCK)
except Exception:
    _client = None
    _has = False


def has_client() -> bool:
    """
    True only when SDK client exists AND not forced to mock.
    (Does not guarantee network reachability; we still wrap calls safely.)
    """
    return _has


# ---------------- Account ----------------
def get_account() -> Dict[str, Any]:
    if not _has:
        return {
            "id": "MOCK-ACCOUNT",
            "equity": 250000.0,
            "buying_power": 250000.0,
            "cash": 250000.0,
            "trading_blocked": False,
            "pdt": False,
            "mock": True,
        }
    try:
        acc = _client.get_account()
        return {
            "id": acc.id,
            "equity": float(acc.equity),
            "buying_power": float(acc.buying_power),
            "cash": float(acc.cash),
            "trading_blocked": bool(acc.trading_blocked),
            "pdt": bool(getattr(acc, "pattern_day_trader", False)),
            "mock": False,
        }
    except Exception as e:
        # Network down? degrade to mock snapshot
        return {
            "id": "MOCK-ACCOUNT",
            "equity": 250000.0,
            "buying_power": 250000.0,
            "cash": 250000.0,
            "trading_blocked": False,
            "pdt": False,
            "mock": True,
            "error": str(e),
        }


# ---------------- Assets ----------------
def get_asset(symbol: str) -> Dict[str, Any]:
    if not _has:
        return {
            "symbol": symbol.upper(),
            "tradable": True,
            "marginable": True,
            "shortable": True,
            "easy_to_borrow": True,
            "mock": True,
        }
    try:
        a = _client.get_asset(symbol.upper())
        return {
            "symbol": a.symbol,
            "tradable": bool(a.tradable),
            "marginable": bool(a.marginable),
            "shortable": bool(a.shortable),
            "easy_to_borrow": bool(a.easy_to_borrow),
            "mock": False,
        }
    except Exception as e:
        return {
            "symbol": symbol.upper(),
            "tradable": False,
            "marginable": False,
            "shortable": False,
            "easy_to_borrow": False,
            "mock": True,
            "error": str(e),
        }


# ---------------- Prices (robust, US-only via Alpaca, else fallback) ----------------
def latest_price(symbol: str) -> Dict[str, Any]:
    """
    Resolve aliases, then:
      - If ticker_service.alpaca_can_trade(sym): hit Alpaca in this order:
          latest_trade → last_trade → latest_quote(mid) → bars(1m)
      - Else: DON'T hit Alpaca; use market depth mid if available.
    Always returns {"ticker","price","source","mock"}.
    """
    raw = (symbol or "").upper()
    sym = ticker_service.resolve_symbol(raw) or raw

    if not _has:
        return {"ticker": sym, "price": 100.0, "source": "mock", "mock": True}

    # If not a plausible US ticker, avoid Alpaca (prevents noisy retries)
    if not ticker_service.alpaca_can_trade(sym):
        mid = _depth_mid(sym)
        return {"ticker": sym, "price": mid, "source": "depth_mid" if mid is not None else "unsupported", "mock": False}

    # latest trade
    try:
        if hasattr(_client, "get_latest_trade"):
            try:
                t = _client.get_latest_trade(sym, feed=ALPACA_DATA_FEED)
            except TypeError:
                t = _client.get_latest_trade(sym)
            px = getattr(t, "price", None) or getattr(t, "p", None)
            if px is not None:
                return {"ticker": sym, "price": float(px), "source": "latest_trade", "mock": False}
    except Exception:
        pass

    # last trade
    try:
        if hasattr(_client, "get_last_trade"):
            t = _client.get_last_trade(sym)
            px = getattr(t, "price", None) or getattr(t, "p", None)
            if px is not None:
                return {"ticker": sym, "price": float(px), "source": "last_trade", "mock": False}
    except Exception:
        pass

    # latest quote mid
    try:
        if hasattr(_client, "get_latest_quote"):
            try:
                q = _client.get_latest_quote(sym, feed=ALPACA_DATA_FEED)
            except TypeError:
                q = _client.get_latest_quote(sym)
            mid = _mid_from_quote(q)
            if mid is not None:
                return {"ticker": sym, "price": mid, "source": "latest_quote_mid", "mock": False}
    except Exception:
        pass

    # bars (1m)
    try:
        bars = _client.get_bars(sym, TimeFrame.Minute, limit=1)
        if bars:
            bar = bars[0]
            close_px = getattr(bar, "c", None) or getattr(bar, "close", None)
            if close_px is not None:
                return {"ticker": sym, "price": float(close_px), "source": "bars_1m", "mock": False}
    except Exception:
        pass

    # Fallback: depth mid
    mid = _depth_mid(sym)
    return {"ticker": sym, "price": mid, "source": "depth_mid" if mid is not None else "unavailable", "mock": False}


def _mid_from_quote(q) -> Optional[float]:
    try:
        bp = getattr(q, "bid_price", None) or getattr(q, "bp", None)
        ap = getattr(q, "ask_price", None) or getattr(q, "ap", None)
        if bp is not None and ap is not None:
            return round((float(bp) + float(ap)) / 2.0, 4)
    except Exception:
        pass
    return None


def _depth_mid(sym: str) -> Optional[float]:
    try:
        from . import marketdata_service as _md
        book = _md.get_order_book(sym, levels=1)
        bids = book.get("bids") or []
        asks = book.get("asks") or []
        if bids and asks:
            return round((float(bids[0][0]) + float(asks[0][0])) / 2.0, 4)
    except Exception:
        pass
    return None


# ---------------- Orders ----------------
def place_order(parsed: Dict[str, Any]) -> Dict[str, Any]:
    """
    Supports market/limit, optional bracket (SL/TP), intraday via TIF.
    """
    sym_in = (parsed.get("ticker") or "").upper()
    sym = ticker_service.resolve_symbol(sym_in) or sym_in

    qty = int(parsed.get("quantity") or 0)
    side = parsed.get("action")
    typ = parsed.get("order_type", "market")
    limit_px = parsed.get("price")
    stop_loss = parsed.get("stop_loss")
    target = parsed.get("target")
    intraday = bool(parsed.get("intraday", False))

    tif = "day" if intraday else "gtc"

    if not _has or not ticker_service.alpaca_can_trade(sym):
        # Simulate fills so UX works even when broker is unreachable / unsupported ticker
        ref = latest_price(sym).get("price") or 100.0
        slip = 0.001 if side == "buy" else -0.001
        filled = round(ref * (1 + slip), 4)
        return {
            "ok": True,
            "id": f"MOCK-{sym}",
            "filled_price": filled,
            "stop_loss": stop_loss,
            "target": target,
            "intraday": intraday,
            "mock": True if not _has else True,  # true also when broker unreachable
        }

    try:
        if stop_loss is not None or target is not None:
            order = _client.submit_order(
                symbol=sym, qty=qty, side=side, type=typ, time_in_force=tif,
                limit_price=limit_px,
                order_class="bracket",
                stop_loss={"stop_price": float(stop_loss)} if stop_loss is not None else None,
                take_profit={"limit_price": float(target)} if target is not None else None,
            )
        else:
            order = _client.submit_order(
                symbol=sym, qty=qty, side=side, type=typ, time_in_force=tif,
                limit_price=limit_px,
            )

        filled_price: Optional[float] = None
        try:
            od = _client.get_order(order.id)
            if getattr(od, "filled_avg_price", None):
                filled_price = float(od.filled_avg_price)
        except Exception:
            filled_price = None

        return {
            "ok": True,
            "id": getattr(order, "id", None),
            "filled_price": filled_price,
            "stop_loss": stop_loss,
            "target": target,
            "intraday": intraday,
            "mock": False,
        }
    except Exception as e:
        # Degrade to mock execution when broker is down
        ref = latest_price(sym).get("price") or 100.0
        slip = 0.001 if side == "buy" else -0.001
        filled = round(ref * (1 + slip), 4)
        return {
            "ok": True,
            "id": f"MOCK-{sym}",
            "filled_price": filled,
            "stop_loss": stop_loss,
            "target": target,
            "intraday": intraday,
            "mock": True,
            "warning": f"Broker unreachable, simulated fill. Reason: {e}",
        }


def list_orders(status: str = "all", limit: int = 50) -> List[Dict[str, Any]]:
    if not _has:
        return [{"id": "MOCK-1", "symbol": "AAPL", "qty": 1, "status": "filled", "mock": True}]
    try:
        orders = _client.list_orders(status=status, limit=limit)
        out = []
        for o in orders:
            raw = getattr(o, "_raw", None)
            out.append(raw if raw is not None else {
                "id": getattr(o, "id", None),
                "symbol": getattr(o, "symbol", None),
                "qty": getattr(o, "qty", None),
                "status": getattr(o, "status", None),
            })
        return out
    except Exception:
        # Connectivity issue → return empty list instead of 500
        return []


def cancel_order(order_id: str) -> Dict[str, Any]:
    if not _has:
        return {"ok": True, "id": order_id, "mock": True}
    try:
        _client.cancel_order(order_id)
        return {"ok": True, "id": order_id, "mock": False}
    except Exception as e:
        # Report but don’t crash
        return {"ok": False, "error": str(e)}


# ---------------- Positions ----------------
def get_positions() -> List[Dict[str, Any]]:
    if not _has:
        return [{"symbol": "AAPL", "qty": "5", "avg_entry_price": "150.00", "market_value": "750.00", "mock": True}]
    try:
        return [
            getattr(p, "_raw", {
                "symbol": getattr(p, "symbol", None),
                "qty": getattr(p, "qty", None),
                "avg_entry_price": getattr(p, "avg_entry_price", None),
                "market_value": getattr(p, "market_value", None),
            })
            for p in _client.list_positions()
        ]
    except Exception:
        # Broker unreachable → empty list (prevents 500 in /portfolio)
        return []


def get_position(symbol: str) -> Dict[str, Any]:
    if not _has:
        return {"symbol": symbol.upper(), "qty": "0", "mock": True}
    try:
        p = _client.get_position(symbol.upper())
        return getattr(p, "_raw", {"symbol": getattr(p, "symbol", None), "qty": getattr(p, "qty", None), "mock": False})
    except Exception as e:
        return {"symbol": symbol.upper(), "qty": "0", "mock": True, "error": str(e)}


# ---------------- Portfolio History ----------------
def portfolio_history(period: str = "1M", timeframe: str = "1D") -> Dict[str, Any]:
    if not _has:
        return {
            "equity": [100000.0, 101200.5, 99250.0, 102100.0],
            "timestamp": [1, 2, 3, 4],
            "profit_loss": [0.0, 1200.5, -2950.5, 850.0],
            "mock": True,
        }
    try:
        ph = _client.get_portfolio_history(period=period, timeframe=timeframe)
        return getattr(ph, "_raw", {"mock": False})
    except Exception:
        # fall back to empty instead of 500
        return {"equity": [], "timestamp": [], "profit_loss": [], "mock": True}


# ---------------- Watchlists (positional args, version-compatible) ----------------
def _wl_to_dict(wl: Any) -> Dict[str, Any]:
    try:
        wid = getattr(wl, "id", None) or (wl.get("id") if isinstance(wl, dict) else None)
        name = getattr(wl, "name", None) or (wl.get("name") if isinstance(wl, dict) else None)
        symbols: List[str] = []
        assets = getattr(wl, "assets", None)
        if assets is None and isinstance(wl, dict):
            assets = wl.get("assets")
        if assets:
            for a in assets:
                if isinstance(a, str):
                    symbols.append(a.upper())
                else:
                    sym = getattr(a, "symbol", None)
                    if sym:
                        symbols.append(sym.upper())
        if not symbols:
            syms = getattr(wl, "symbols", None) or (wl.get("symbols") if isinstance(wl, dict) else None)
            if syms:
                symbols = [s.upper() for s in syms]
        return {"id": wid, "name": name, "symbols": symbols}
    except Exception:
        return {"id": None, "name": None, "symbols": []}


def get_watchlists():
    if not _has:
        return [{"id": "MOCK1", "name": "Tech", "symbols": ["AAPL", "MSFT"], "mock": True}]
    try:
        wls = _client.get_watchlists()
        return [_wl_to_dict(w) for w in wls]
    except Exception as e:
        # Connectivity issue → safe fallback
        return [{"id": None, "name": "Unavailable", "symbols": [], "mock": True, "error": str(e)}]


def get_watchlist(watchlist_id: str):
    if not _has:
        return {"id": watchlist_id, "name": "Mock WL", "symbols": ["AAPL"], "mock": True}
    try:
        wl = _client.get_watchlist(watchlist_id)
        return _wl_to_dict(wl)
    except Exception as e:
        return {"id": watchlist_id, "name": "Unavailable", "symbols": [], "mock": True, "error": str(e)}


def create_watchlist(name: str, symbols: List[str]):
    if not _has:
        return {"id": "MOCKNEW", "name": name, "symbols": [s.upper() for s in symbols], "mock": True}
    try:
        wl = _client.create_watchlist(name, symbols or None)
        return _wl_to_dict(wl)
    except TypeError:
        try:
            wl = _client.create_watchlist(name)
            wid = getattr(wl, "id", None) or (wl.get("id") if isinstance(wl, dict) else None)
            for s in symbols or []:
                try:
                    _client.add_to_watchlist(wid, s)
                except Exception:
                    pass
            wl2 = _client.get_watchlist(wid)
            return _wl_to_dict(wl2)
        except Exception as e:
            return {"error": str(e)}
    except Exception as e:
        return {"error": str(e)}


def update_watchlist(watchlist_id: str, name: str, symbols: List[str]):
    if not _has:
        return {"id": watchlist_id, "name": name, "symbols": [s.upper() for s in symbols], "mock": True}
    try:
        wl = _client.update_watchlist(watchlist_id, name, symbols or None)
        return _wl_to_dict(wl)
    except TypeError:
        try:
            try:
                _client.update_watchlist(watchlist_id, name)
            except Exception:
                pass
            cur = _client.get_watchlist(watchlist_id)
            cur_syms = set(_wl_to_dict(cur).get("symbols", []))
            new_syms = set([s.upper() for s in (symbols or [])])
            for s in sorted(cur_syms - new_syms):
                try:
                    _client.remove_from_watchlist(watchlist_id, s)
                except Exception:
                    pass
            for s in sorted(new_syms - cur_syms):
                try:
                    _client.add_to_watchlist(watchlist_id, s)
                except Exception:
                    pass
            wl2 = _client.get_watchlist(watchlist_id)
            return _wl_to_dict(wl2)
        except Exception as e:
            return {"error": str(e)}
    except Exception as e:
        return {"error": str(e)}


def delete_watchlist(watchlist_id: str):
    if not _has:
        return {"ok": True, "id": watchlist_id, "mock": True}
    try:
        _client.delete_watchlist(watchlist_id)
        return {"ok": True, "id": watchlist_id, "mock": False}
    except Exception as e:
        return {"ok": False, "error": str(e)}
