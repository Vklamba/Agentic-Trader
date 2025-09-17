// frontend/src/components/PlaceOrder.jsx
import { motion } from "framer-motion";
import { useEffect, useState } from "react";
import { chat } from "../api/api.js";
import { useTicker } from "../context/TickerContext";

export default function PlaceOrder() {
  // Shared ticker context (keeps all panels in sync)
  const { ticker: sharedTicker, setTicker: setSharedTicker } = useTicker();

  // UI fields (populated from AI preview)
  const [ticker, setTicker] = useState(sharedTicker || "");
  const [side, setSide] = useState("buy");
  const [qty, setQty] = useState(0);
  const [orderType, setOrderType] = useState("market");
  const [limitPrice, setLimitPrice] = useState("");
  const [intraday, setIntraday] = useState(false);
  const [stopLoss, setStopLoss] = useState("");
  const [target, setTarget] = useState("");

  // Preview
  const [verification, setVerification] = useState("");
  const [confirmPayload, setConfirmPayload] = useState(null); // {userId, originalText}
  const [confirming, setConfirming] = useState(false);
  const [msg, setMsg] = useState("");

  // Keep local ticker synced with context
  useEffect(() => {
    if (sharedTicker && sharedTicker !== ticker) {
      setTicker(sharedTicker);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sharedTicker]);

  // Helper: push symbol to context + legacy event (for MarketDepth compatibility)
  const pushSymbol = (sym) => {
    const S = (sym || "").toUpperCase();
    if (!S) return;
    setSharedTicker(S);
    window.dispatchEvent(new CustomEvent("hal:symbolSelected", { detail: { symbol: S } }));
  };

  // Listen for AI preview and fill the panel
  useEffect(() => {
    const onPreview = (e) => {
      const { parsed, verification: vText, originalText, userId } = e.detail || {};
      if (!parsed) return;

      const sym = parsed.ticker || "";
      setTicker(sym);
      pushSymbol(sym);

      setSide(parsed.action || "buy");
      setQty(parsed.quantity || 0);
      setOrderType(parsed.order_type || "market");
      setLimitPrice(parsed.price ?? "");
      setIntraday(!!parsed.intraday);
      setStopLoss(parsed.stop_loss ?? "");
      setTarget(parsed.target ?? "");
      setVerification(vText || "Review the details, then Confirm to place the order.");
      setConfirmPayload({ userId, originalText });
      setMsg("");
    };

    window.addEventListener("hal:tradePreview", onPreview);
    return () => window.removeEventListener("hal:tradePreview", onPreview);
  }, []);

  // Confirm
  const doConfirm = async () => {
    if (!confirmPayload?.userId || !confirmPayload?.originalText) return;
    try {
      setConfirming(true);
      setMsg("");
      const res = await chat({
        user_id: confirmPayload.userId,
        message: confirmPayload.originalText,
        confirm: true,
      });
      if (res?.type === "trade_ok") {
        setMsg(res.text || "Order placed.");
        // after trade, ensure the shared ticker is still this ticker
        pushSymbol(ticker);
        // ask portfolio to refresh (Home/Portfolio page listeners)
        window.dispatchEvent(new CustomEvent("hal:portfolioRefresh"));
      } else if (res?.type === "trade_preview") {
        setVerification(res.verification || "Preview updated.");
      } else {
        setMsg(res?.text || "Done.");
      }
    } catch (err) {
      console.error(err);
      setMsg("Order failed.");
    } finally {
      setConfirming(false);
    }
  };

  return (
    <motion.div
      initial={{ y: 40, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ duration: 0.5, ease: "easeOut" }}
      className="p-5 bg-gradient-to-br from-gray-900 via-gray-800 to-black rounded-2xl border border-gray-700 w-full shadow-lg text-gray-200"
    >
      <h3 className="font-semibold text-lg text-yellow-400 mb-3">📝 Place Order</h3>

      {/* Side */}
      <label className="block text-sm mb-1 text-gray-300">Side</label>
      <div className="grid grid-cols-2 gap-3 mb-4">
        <button
          className={`flex-1 border py-2 rounded-lg shadow-md transition-transform hover:scale-[1.02] ${
            side === "buy" ? "bg-green-600 border-green-400 text-black" : "bg-transparent border-gray-600 text-gray-200"
          }`}
          onClick={() => setSide("buy")}
        >
          Buy
        </button>
        <button
          className={`flex-1 border py-2 rounded-lg shadow-md transition-transform hover:scale-[1.02] ${
            side === "sell" ? "bg-red-600 border-red-400 text-black" : "bg-transparent border-gray-600 text-gray-200"
          }`}
          onClick={() => setSide("sell")}
        >
          Sell
        </button>
      </div>

      {/* Ticker + Qty */}
      <div className="grid grid-cols-2 gap-3 mb-4">
        <div>
          <label className="block text-sm mb-1 text-gray-300">Ticker</label>
          <input
            type="text"
            value={ticker}
            onChange={(e) => {
              const v = e.target.value.toUpperCase();
              setTicker(v);
              pushSymbol(v); // keep MD + Chat in sync as user types
            }}
            className="w-full border border-gray-600 bg-gray-800 rounded-lg p-2 text-gray-200 placeholder-gray-500 focus:border-green-400 focus:ring-1 focus:ring-green-400 outline-none"
            placeholder="AAPL"
          />
        </div>
        <div>
          <label className="block text-sm mb-1 text-gray-300">Quantity</label>
          <input
            type="number"
            value={qty}
            onChange={(e) => setQty(Number(e.target.value))}
            className="w-full border border-gray-600 bg-gray-800 rounded-lg p-2 text-gray-200 placeholder-gray-500 focus:border-green-400 focus:ring-1 focus:ring-green-400 outline-none"
            placeholder="0"
          />
        </div>
      </div>

      {/* Order Type + Price */}
      <div className="grid grid-cols-2 gap-3 mb-4">
        <div>
          <label className="block text-sm mb-1 text-gray-300">Order Type</label>
          <select
            value={orderType}
            onChange={(e) => setOrderType(e.target.value)}
            className="w-full border border-gray-600 bg-gray-800 rounded-lg p-2 text-gray-200 focus:border-blue-400 focus:ring-1 focus:ring-blue-400 outline-none"
          >
            <option value="market">Market</option>
            <option value="limit">Limit</option>
          </select>
        </div>
        <div>
          <label className="block text-sm mb-1 text-gray-300">Limit Price</label>
          <input
            type="number"
            value={limitPrice}
            onChange={(e) => setLimitPrice(e.target.value)}
            disabled={orderType !== "limit"}
            className={`w-full border rounded-lg p-2 text-gray-200 placeholder-gray-500 outline-none ${
              orderType === "limit"
                ? "bg-gray-800 border-gray-600 focus:border-green-400 focus:ring-1 focus:ring-green-400"
                : "bg-gray-700 border-gray-700 cursor-not-allowed text-gray-400"
            }`}
            placeholder="e.g. 280"
          />
        </div>
      </div>

      {/* Intraday + SL/TP */}
      <div className="flex items-center justify-between mb-4">
        <span className="text-gray-300">Intraday (MIS)</span>
        <input
          type="checkbox"
          checked={intraday}
          onChange={(e) => setIntraday(e.target.checked)}
          className="w-4 h-4 accent-green-500"
        />
      </div>

      <div className="grid grid-cols-2 gap-3 mb-4">
        <div>
          <label className="block text-sm mb-1 text-gray-300">Stop Loss</label>
          <input
            type="number"
            value={stopLoss}
            onChange={(e) => setStopLoss(e.target.value)}
            className="w-full border border-gray-600 bg-gray-800 rounded-lg p-2 text-gray-200 placeholder-gray-500 focus:border-red-400 focus:ring-1 focus:ring-red-400 outline-none"
            placeholder="optional"
          />
        </div>
        <div>
          <label className="block text-sm mb-1 text-gray-300">Target</label>
          <input
            type="number"
            value={target}
            onChange={(e) => setTarget(e.target.value)}
            className="w-full border border-gray-600 bg-gray-800 rounded-lg p-2 text-gray-200 placeholder-gray-500 focus:border-blue-400 focus:ring-1 focus:ring-blue-400 outline-none"
            placeholder="optional"
          />
        </div>
      </div>

      {/* Verification from AI */}
      {verification && (
        <div className="mb-4 p-3 rounded-lg bg-gray-800 border border-gray-700">
          <p className="text-sm text-gray-300 whitespace-pre-line">{verification}</p>
        </div>
      )}

      {/* Confirm */}
      <button
        onClick={doConfirm}
        disabled={!confirmPayload || confirming}
        className="w-full bg-gradient-to-r from-green-500 to-green-600 text-white py-2 rounded-lg font-medium shadow-md hover:scale-[1.02] transition-transform disabled:opacity-60 disabled:cursor-not-allowed"
      >
        {confirming ? "Placing..." : "Confirm"}
      </button>

      {msg && <p className="text-sm mt-2">{msg}</p>}
    </motion.div>
  );
}
