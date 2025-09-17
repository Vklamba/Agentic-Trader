HAL Trading Assistant — README

An end-to-end demo of an AI trading assistant:

* Chat in plain English: “price of AAPL”, “buy 1 AAPL at market”, etc.
* One-by-one follow-ups for orders (buy/sell, qty, market/limit, SL/TP…).
* Market Depth that tracks the same ticker as chat.
* A “Place Order” panel that auto-fills from chat previews.
* Watchlists, Portfolio, Trades History.
* Works live with Alpaca, or fully mocked if keys/network aren’t available.

---

0. Prerequisites

* Python 3.10+ (3.11/3.12 OK)
* Node.js 18+ (20+ recommended) and npm
* Git (optional, to clone the repo)
* Open AI
* Alpaca 

------------------------------------------------------------------------------------------------------
------------------------------------------------------------------------------------------------------

1. Quick Start

Backend (FastAPI)

cd backend
python -m venv .venv

Windows: .venv\Scripts\activate
macOS/Linux: source .venv/bin/activate

pip install -r requirements.txt

If requirements.txt is missing, create it with:
fastapi==0.115.0
uvicorn\[standard]==0.30.6
pydantic==2.8.2
alpaca-trade-api==3.2.0
python-dotenv==1.0.1
requests==2.32.3

Create a .env file (see section 2) then run:
uvicorn app.main\:app --reload --port 8000

API base: [http://localhost:8000/api](http://localhost:8000/api)

On first run, the backend creates backend/data/memory.json and seeds a demo account balance (mock mode).

Frontend (React + Vite)

cd frontend
npm i

Create frontend/.env (see section 2) then run:
npm run dev

Vite dev server usually at: [http://localhost:5173](http://localhost:5173)

------------------------------------------------------------------------------------------------------
------------------------------------------------------------------------------------------------------

2. Configuration

Backend .env (backend/.env)

ALPACA\_API\_KEY=
ALPACA\_SECRET\_KEY=
ALPACA\_BASE\_URL=[https://paper-api.alpaca.markets/v2](https://paper-api.alpaca.markets/v2)
ALPACA\_DATA\_FEED=iex
OPENAI\_API\_KEY=

Leave keys empty to run in mock mode.
If Alpaca is missing/invalid/unreachable, backend auto-falls back to mock.
If OpenAI is missing, assistant still parses/asks follow-ups locally.

Frontend .env (frontend/.env)

VITE\_API\_URL=[http://localhost:8000/api](http://localhost:8000/api)

------------------------------------------------------------------------------------------------------
------------------------------------------------------------------------------------------------------

3. What You Get

Home (3 cards):

* AI Trading Assistant: type “price of AAPL” or “buy 1 AAPL at market”.
* Market Depth: live top-of-book (best bid/ask).
* Place Order: auto-fills from chat preview; confirm to execute.

Watchlists: manage symbols, prices, P/L (local or optional Alpaca sync).
Portfolio: snapshot with unrealized P/L and equity; shows Alpaca positions if live.
Trades: complete trade history (side, qty, price, SL/TP, time).

Tip: All three Home cards (AI, Market Depth, Place Order) stay in sync on the same ticker.

------------------------------------------------------------------------------------------------------
------------------------------------------------------------------------------------------------------

4. API Overview (for devs & testers)

All endpoints live under /api.

Session

* GET /session/bootstrap?existing\_user\_id=...
* Returns { user\_id }

Status

* GET /status
* Returns { alpaca\_mode, openai\_mode, account?, server\_time }

Chat & Trade

* POST /chat { user\_id, message, confirm? }
* POST /trade { user\_id, message, confirm? }

Market Data

* GET /price?ticker=SYMBOL
* GET /depth?ticker=SYMBOL\&levels=10

Portfolio & Orders

* GET /portfolio/{user\_id}?include\_broker=true
* GET /orders?status=all\&limit=50
* DELETE /orders/{order\_id}
* GET /positions
* GET /account

Watchlists (local memory)

* GET /watchlists/{user\_id}
* POST /watchlists/{user\_id} { name }
* PUT /watchlists/{user\_id}/rename { watchlist\_id, new\_name }
* POST /watchlists/{user\_id}/add { watchlist\_id, symbol }
* POST /watchlists/{user\_id}/remove { watchlist\_id, symbol }

Watchlists (direct Alpaca)

* GET /alpaca/watchlists
* GET /alpaca/watchlists/{watchlist\_id}
* POST /alpaca/watchlists
* PUT /alpaca/watchlists/{watchlist\_id}
* DELETE /alpaca/watchlists/{watchlist\_id}

Example cURL commands are available in the markdown version.

------------------------------------------------------------------------------------------------------
------------------------------------------------------------------------------------------------------

5. How the UI stays in sync

* Price or trade request → broadcasts hal\:symbolSelected { symbol }.
* Market Depth reloads for that symbol.
* Trade preview → broadcasts hal\:tradePreview for Place Order auto-fill.
* Confirmed trade → broadcasts hal\:portfolioRefresh to update Portfolio/Trades.

------------------------------------------------------------------------------------------------------
------------------------------------------------------------------------------------------------------

6. Troubleshooting

Blank cards / no data:

* Ensure both servers are running.
* Backend: uvicorn app.main\:app --reload --port 8000
* Frontend: npm run dev
* Check frontend/.env has VITE\_API\_URL=[http://localhost:8000/api](http://localhost:8000/api)

Cash / Equity show 0:

* App needs a valid user\_id. Clear localStorage keys and refresh.

Alpaca connection errors:

* Leave Alpaca keys empty to run in mock mode.

“MemoryStore has no attribute init\_user”:

* Use the updated services/memory.py.

CORS/ports:

* Keep backend on 8000 and frontend on 5173 (default). Update env if changed.

------------------------------------------------------------------------------------------------------
------------------------------------------------------------------------------------------------------

7. Project Structure (at a glance)

backend/app/

* main.py
* api/routes.py
* models/schemas.py
* services/ (alpaca\_service.py, ticker\_service.py, marketdata\_service.py, memory.py, openai\_service.py, validation.py, insight\_service.py, trade\_service.py)
  backend/data/memory.json (auto-created)

frontend/src/

* api/api.js
* App.jsx
* main.jsx
* routes/AppRoutes.jsx
* pages/ (Home.jsx, Watchlists.jsx, Portfolio.jsx, TradesHistory.jsx)
* components/ (AITradingAssistant.jsx, MarketDepth.jsx, PlaceOrder.jsx, Navbar.jsx, Sidebar.jsx)
* context/TickerContext.jsx
  frontend/.env



