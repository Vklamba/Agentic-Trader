import { motion } from "framer-motion";
import { useState } from "react";
import { useOutletContext } from "react-router-dom";
import { chat } from "../api/api.js";

export default function AITradingAssistant() {
  const { userId, symbol, setSymbol, setPendingTrade } = useOutletContext();
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(false);
  const [log, setLog] = useState([
    { role: "assistant", text: `Hi! Say “price of ${symbol}” or “buy 1 ${symbol} at market”.` },
  ]);

  const append = (msg) => setLog((l) => [...l, msg]);

  const handleChatResponse = (res, originalText) => {
    if (res.ticker) {
      setSymbol(res.ticker);
      window.dispatchEvent(new CustomEvent("hal:symbolSelected", { detail: { symbol: res.ticker } }));
    }

    switch (res.type) {
      case "smalltalk":
      case "price_answer":
        append({ role: "assistant", text: res.text });
        break;
      case "need_input":
        append({ role: "assistant", text: res.question });
        break;
      case "trade_preview": {
        const detail = { ...res, originalText, userId };
        setPendingTrade(res);
        window.dispatchEvent(new CustomEvent("hal:tradePreview", { detail }));
        append({ role: "assistant", text: res.verification || "Preview ready in Place Order." });
        break;
      }
      case "trade_ok":
        append({ role: "assistant", text: res.text || "Order placed." });
        window.dispatchEvent(new CustomEvent("hal:portfolioRefresh"));
        break;
      default:
        append({ role: "assistant", text: res.text || "Okay." });
    }
  };

  const handleSend = async () => {
    if (!userId || !text.trim() || loading) return;
    const message = text.trim();
    append({ role: "user", text: message });
    setText("");
    setLoading(true);
    try {
      const res = await chat({ user_id: userId, message, confirm: false });
      handleChatResponse(res, message);
    } catch (err) {
      console.error(err);
      append({ role: "assistant", text: "Hmm, I couldn't reach the server." });
    } finally {
      setLoading(false);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <motion.div
      initial={{ y: 40, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ duration: 0.5, ease: "easeOut" }}
      className="p-5 bg-gradient-to-br from-gray-900 via-gray-800 to-black rounded-2xl border border-gray-700 w-full text-gray-200 shadow-lg"
    >
      <h3 className="font-semibold mb-3 text-lg text-green-400">AI Trading Assistant 🤖</h3>
      <p className="text-sm text-gray-400 mb-4">
        Ask prices or place orders in natural language. I will ask follow-ups one-by-one.
      </p>

      <div className="flex gap-2 mb-4">
        <input
          type="text"
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={`buy ${symbol} at market`}
          className="flex-1 px-4 py-2 rounded-lg bg-gray-800 border border-gray-700 text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-green-500"
        />
        <button
          onClick={handleSend}
          disabled={!userId || loading || !text.trim()}
          className="px-6 py-2 bg-gradient-to-r from-green-500 to-green-600 text-white rounded-lg font-medium shadow-md hover:scale-[1.02] transition-transform disabled:opacity-60 disabled:cursor-not-allowed"
        >
          {loading ? "Sending..." : "Send"}
        </button>
      </div>

      <div className="space-y-2 max-h-60 overflow-y-auto pr-1">
        {log.map((m, i) => (
          <div key={i} className={`text-sm ${m.role === "user" ? "text-white" : "text-gray-300"}`}>
            <span className="font-semibold">{m.role === "user" ? "You" : "HAL"}:</span>{" "}
            <span>{m.text}</span>
          </div>
        ))}
      </div>
    </motion.div>
  );
}
