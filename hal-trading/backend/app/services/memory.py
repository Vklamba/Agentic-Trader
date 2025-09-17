# backend/app/services/memory.py
import json
import os
import threading
import time
import uuid
from typing import Any, Dict, List, Optional


def _project_root() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    # backend/app/services -> backend
    return os.path.abspath(os.path.join(here, "..", ".."))


class MemoryStore:
    """
    Lightweight JSON-backed store used across routes:
      - Conversations (history)
      - Trades (trade_history)
      - Portfolio (positions + cash)
      - Watchlists
      - Context (for chat carry-over: last_symbol, last_intent, etc.)
      - Bindings (map an external key to a stable user_id)
      - Seeded flags (per-user one-time init)

    File layout (compatible with your existing memory.json):
    {
      "history": { "<user_id>": [ {role, content}, ... ] },
      "trades": { "<user_id>": [ {...}, ... ] },
      "portfolio": { "<user_id>": { "AAPL": {"qty": 1, "avg_cost": 100.0}, ... } },
      "cash": { "<user_id>": 250000.0 },
      "watchlists": {
        "<user_id>": {
          "<wl_id>": {"id": "<wl_id>", "name": "Main", "symbols": ["AAPL"], "alpaca_id": null}
        }
      },
      "context": { "<user_id>": { "last_symbol": "...", ... } },
      "seeded": { "<user_id>": true },
      "bindings": { "<binding_key>": "<user_id>" }
    }
    """

    def __init__(self, path: Optional[str] = None):
        default_path = os.path.join(_project_root(), "data", "memory.json")
        self.path = path or os.getenv("MEMORY_DB_PATH", default_path)
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self._lock = threading.RLock()
        self._data = {
            "history": {},
            "trades": {},
            "portfolio": {},
            "cash": {},
            "watchlists": {},
            "context": {},
            "seeded": {},
            "bindings": {},
        }
        self._load()

    # ---------- low-level io ----------
    def _load(self) -> None:
        with self._lock:
            if not os.path.exists(self.path):
                self._save()
                return
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    # Merge keys so older files remain compatible
                    for k in self._data.keys():
                        if k not in data:
                            data[k] = {} if k != "seeded" else {}
                    self._data = data
            except Exception:
                # If file is corrupted, back it up and start fresh
                backup = f"{self.path}.bak-{int(time.time())}"
                try:
                    if os.path.exists(self.path):
                        os.replace(self.path, backup)
                except Exception:
                    pass
                self._data = {
                    "history": {},
                    "trades": {},
                    "portfolio": {},
                    "cash": {},
                    "watchlists": {},
                    "context": {},
                    "seeded": {},
                    "bindings": {},
                }
                self._save()

    def _save(self) -> None:
        with self._lock:
            tmp = f"{self.path}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2, ensure_ascii=False)
            os.replace(tmp, self.path)

    # ---------- user lifecycle ----------
    def init_user(self, user_id: str) -> None:
        """Ensure all collections exist for the user. Create a default watchlist."""
        with self._lock:
            self._data["history"].setdefault(user_id, [])
            self._data["trades"].setdefault(user_id, [])
            self._data["portfolio"].setdefault(user_id, {})
            self._data["cash"].setdefault(user_id, 250000.0)  # default mock cash
            self._data["watchlists"].setdefault(user_id, {})
            self._data["context"].setdefault(user_id, {})
            self._data["seeded"].setdefault(user_id, False)

            # Seed one-time items
            if not self._data["seeded"][user_id]:
                # Create a default watchlist "Main" if none exist
                if not self._data["watchlists"][user_id]:
                    wl_id = uuid.uuid4().hex[:8]
                    self._data["watchlists"][user_id][wl_id] = {
                        "id": wl_id,
                        "name": "Main",
                        "symbols": [],
                        "alpaca_id": None,
                    }
                self._data["seeded"][user_id] = True
            self._save()

    def user_for_binding(self, binding_key: str, create: bool = True) -> Optional[str]:
        """
        Lookup or create a stable user_id for a given external key.
        Example binding_key: "alpaca:<account_id>" or "browser:<uuid>"
        """
        if not binding_key:
            return None
        with self._lock:
            existing = self._data["bindings"].get(binding_key)
            if existing:
                return existing
            if not create:
                return None

            # Use the binding key as user_id if it looks like your old style
            if binding_key.startswith("alpaca:"):
                user_id = binding_key
            else:
                user_id = f"user_{uuid.uuid4().hex[:12]}"

            self._data["bindings"][binding_key] = user_id
            self.init_user(user_id)
            self._save()
            return user_id

    # ---------- context ----------
    def set_context(self, user_id: str, ctx: Dict[str, Any]) -> None:
        with self._lock:
            self._data["context"][user_id] = ctx or {}
            self._save()

    def get_context(self, user_id: str) -> Dict[str, Any]:
        with self._lock:
            return dict(self._data["context"].get(user_id, {}))

    # ---------- chat history ----------
    def history(self, user_id: str) -> List[Dict[str, str]]:
        with self._lock:
            return list(self._data["history"].get(user_id, []))

    def add_user_message(self, user_id: str, content: str) -> None:
        with self._lock:
            self._data["history"].setdefault(user_id, []).append(
                {"role": "user", "content": content}
            )
            self._save()

    def add_assistant_message(self, user_id: str, content: str) -> None:
        with self._lock:
            self._data["history"].setdefault(user_id, []).append(
                {"role": "assistant", "content": content}
            )
            self._save()

    # ---------- trades ----------
    def trade_history(self, user_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._data["trades"].get(user_id, []))

    def add_trade(self, user_id: str, trade_record: Dict[str, Any]) -> None:
        with self._lock:
            self._data["trades"].setdefault(user_id, []).append(trade_record)
            self._save()

    # ---------- portfolio + cash ----------
    def portfolio(self, user_id: str) -> Dict[str, Dict[str, Any]]:
        with self._lock:
            return dict(self._data["portfolio"].get(user_id, {}))

    def apply_trade_to_portfolio(self, user_id: str, symbol: str, qty_delta: int, price: float) -> None:
        """
        Updates average cost on buys; reduces qty on sells; removes symbol if qty hits zero.
        """
        sym = (symbol or "").upper()
        if not sym or not qty_delta:
            return
        with self._lock:
            positions = self._data["portfolio"].setdefault(user_id, {})
            pos = positions.get(sym, {"qty": 0, "avg_cost": None})
            prev_qty = int(pos.get("qty") or 0)
            prev_avg = pos.get("avg_cost")

            new_qty = prev_qty + int(qty_delta)
            if qty_delta > 0:
                # buy: recalc weighted avg
                if prev_qty > 0 and prev_avg is not None:
                    new_avg = ((prev_qty * float(prev_avg)) + (qty_delta * float(price))) / float(new_qty)
                else:
                    new_avg = float(price)
                pos["avg_cost"] = round(new_avg, 4)
                pos["qty"] = new_qty
                positions[sym] = pos
            else:
                # sell: reduce qty, keep avg
                new_qty = max(0, new_qty)
                if new_qty == 0:
                    positions.pop(sym, None)
                else:
                    pos["qty"] = new_qty
                    positions[sym] = pos

            self._data["portfolio"][user_id] = positions
            self._save()

    def get_cash(self, user_id: str) -> float:
        with self._lock:
            return float(self._data["cash"].get(user_id, 0.0))

    def update_cash(self, user_id: str, delta: float) -> None:
        with self._lock:
            cur = float(self._data["cash"].get(user_id, 0.0))
            self._data["cash"][user_id] = round(cur + float(delta), 4)
            self._save()

    # ---------- watchlists ----------
    def get_watchlists(self, user_id: str) -> Dict[str, Dict[str, Any]]:
        with self._lock:
            return dict(self._data["watchlists"].get(user_id, {}))

    def create_watchlist(self, user_id: str, name: str, alpaca_id: Optional[str] = None) -> Dict[str, Any]:
        with self._lock:
            all_wl = self._data["watchlists"].setdefault(user_id, {})
            wl_id = uuid.uuid4().hex[:8]
            wl = {"id": wl_id, "name": name, "symbols": [], "alpaca_id": alpaca_id}
            all_wl[wl_id] = wl
            self._save()
            return wl

    def rename_watchlist(self, user_id: str, watchlist_id: str, new_name: str) -> Dict[str, Any]:
        with self._lock:
            all_wl = self._data["watchlists"].setdefault(user_id, {})
            wl = all_wl.get(watchlist_id)
            if not wl:
                raise KeyError("watchlist not found")
            wl["name"] = new_name
            all_wl[watchlist_id] = wl
            self._save()
            return wl

    def add_symbol_to_watchlist(self, user_id: str, watchlist_id: str, symbol: str) -> Dict[str, Any]:
        sym = (symbol or "").upper()
        with self._lock:
            all_wl = self._data["watchlists"].setdefault(user_id, {})
            wl = all_wl.get(watchlist_id)
            if not wl:
                raise KeyError("watchlist not found")
            syms = set(wl.get("symbols") or [])
            syms.add(sym)
            wl["symbols"] = sorted(syms)
            all_wl[watchlist_id] = wl
            self._save()
            return wl

    def remove_symbol_from_watchlist(self, user_id: str, watchlist_id: str, symbol: str) -> Dict[str, Any]:
        sym = (symbol or "").upper()
        with self._lock:
            all_wl = self._data["watchlists"].setdefault(user_id, {})
            wl = all_wl.get(watchlist_id)
            if not wl:
                raise KeyError("watchlist not found")
            wl["symbols"] = [s for s in (wl.get("symbols") or []) if s.upper() != sym]
            all_wl[watchlist_id] = wl
            self._save()
            return wl


# Module-level singleton
memory = MemoryStore()
