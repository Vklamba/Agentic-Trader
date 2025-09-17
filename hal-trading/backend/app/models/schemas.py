# backend/app/models/schemas.py
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

# ---------- Chat / AI ----------

class ChatCommand(BaseModel):
    user_id: str
    message: str
    confirm: bool = False

class ChatResponse(BaseModel):
    # type: smalltalk | price_answer | need_input | trade_preview | trade_ok | error
    type: str
    text: Optional[str] = None
    question: Optional[str] = None
    suggestions: Optional[List[str]] = None

    # for price_answer
    ticker: Optional[str] = None
    latest: Optional[float] = None
    best_bid: Optional[float] = None
    best_ask: Optional[float] = None
    depth: Optional[Dict[str, Any]] = None

    # for trade_preview / trade_ok
    parsed: Optional[Dict[str, Any]] = None
    verification: Optional[str] = None
    risk_check: Optional[str] = None
    alpaca: Optional[Dict[str, Any]] = None
    portfolio: Optional[Dict[str, Any]] = None


# ---------- Trading ----------

class TradeCommand(BaseModel):
    user_id: str
    message: str
    confirm: bool = False

class ParsedTrade(BaseModel):
    action: Optional[str] = Field(default=None, description="buy | sell")
    ticker: Optional[str] = None
    quantity: Optional[int] = None
    order_type: str = Field(default="market", description="market | limit")
    price: Optional[float] = None
    intraday: bool = False
    stop_loss: Optional[float] = None
    target: Optional[float] = None
    intent: Optional[str] = Field(default="trade", description="trade | price_query | smalltalk")

class TradeResponse(BaseModel):
    status: str
    parsed: Optional[Dict[str, Any]] = None
    verification: Optional[str] = None
    risk_check: Optional[str] = None
    alpaca: Optional[Dict[str, Any]] = None
    portfolio: Optional[Dict[str, Any]] = None


# ---------- Watchlists ----------

class WatchlistCreate(BaseModel):
    name: str

class WatchlistRename(BaseModel):
    watchlist_id: str
    new_name: str

class WatchlistAddSymbol(BaseModel):
    watchlist_id: str
    symbol: str

class WatchlistRemoveSymbol(BaseModel):
    watchlist_id: str
    symbol: str
