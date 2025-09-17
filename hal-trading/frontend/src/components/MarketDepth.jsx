// frontend/src/components/MarketDepth.jsx
import { motion } from "framer-motion";
import { useEffect, useMemo, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { getDepth, getPrice } from "../api/api.js";

/**
 * Reads symbol from Outlet context (App).
 * Refetches when `symbol` changes.
 */
export default function MarketDepth({ levels = 10 }) {
  const { symbol, setSymbol } = useOutletContext();
  const [book, setBook] = useState({ bids: [], asks: [], source: null });
  const [price, setPrice] = useState(null); // server LTP
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState("");

  // Compute L1 best bid/ask and mid from current book
  const { bestBid, bestAsk, depthMid } = useMemo(() => {
    const bb = book?.bids?.[0]?.[0] ?? null;
    const ba = book?.asks?.[0]?.[0] ?? null;
    const mid =
      bb != null && ba != null
        ? Math.round(((Number(bb) + Number(ba)) / 2) * 10000) / 10000
        : null;
    return { bestBid: bb, bestAsk: ba, depthMid: mid };
  }, [book]);

  // Final LTP to display (prefer backend price; else depth mid)
  const displayPrice =
    price != null ? Number(price) : depthMid != null ? Number(depthMid) : null;

  const fetchAll = async (sym) => {
    if (!sym) return;
    setLoading(true);
    setErr("");
    try {
      const [d, p] = await Promise.all([getDepth(sym, levels), getPrice(sym)]);
      setBook(d?.book || { bids: [], asks: [], source: null });
      setPrice(p?.price ?? null);
    } catch (e) {
      console.error(e);
      setErr("Could not load market depth right now.");
    } finally {
      setLoading(false);
    }
  };

  // Refetch whenever symbol changes
  useEffect(() => {
    if (symbol) fetchAll(symbol);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [symbol]);

  const fmt = (n) =>
    n == null ? "—" : Number(n).toLocaleString(undefined, { maximumFractionDigits: 4 });
  const ladderBids = useMemo(() => (book?.bids || []).slice(0, levels), [book, levels]);
  const ladderAsks = useMemo(() => (book?.asks || []).slice(0, levels), [book, levels]);

  return (
    <motion.div
      initial={{ y: 40, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ duration: 0.5, ease: "easeOut" }}
      className="p-5 bg-gradient-to-br from-gray-900 via-gray-800 to-black rounded-2xl border border-gray-700 w-full text-gray-200 shadow-lg"
    >
      {/* Header */}
      <div className="flex items-center justify-between mb-3">
        <h3 className="font-semibold text-lg text-blue-400">Market Depth</h3>
        <div className="flex items-center gap-2">
          <span className="text-sm text-gray-400">Symbol</span>
          <input
            value={symbol || ""}
            onChange={(e) => setSymbol(e.target.value.toUpperCase())}
            onBlur={() => symbol && fetchAll(symbol)}
            className="px-2 py-1 rounded-md bg-gray-800 border border-gray-700 text-gray-200 text-sm w-28 focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>
      </div>

      {/* Top bar: LTP / BB / BA */}
      <div className="grid grid-cols-3 gap-3 mb-4">
        <div className="rounded-lg bg-gray-800 border border-gray-700 p-3">
          <div className="text-xs text-gray-400">LTP</div>
          <div className="text-xl font-semibold">{displayPrice != null ? fmt(displayPrice) : "N/A"}</div>
          {price == null && depthMid != null && (
            <div className="text-[10px] text-gray-500">from depth mid</div>
          )}
        </div>
        <div className="rounded-lg bg-gray-800 border border-gray-700 p-3">
          <div className="text-xs text-gray-400">Best Bid</div>
          <div className="text-lg">{bestBid != null ? fmt(bestBid) : "—"}</div>
        </div>
        <div className="rounded-lg bg-gray-800 border border-gray-700 p-3">
          <div className="text-xs text-gray-400">Best Ask</div>
          <div className="text-lg">{bestAsk != null ? fmt(bestAsk) : "—"}</div>
        </div>
      </div>

      {/* Ladder */}
      <div className="grid grid-cols-2 gap-4">
        {/* Asks */}
        <div className="rounded-lg bg-gray-800 border border-gray-700 p-3">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-gray-300">Asks</span>
            <span className="text-[10px] text-gray-500">Top {levels}</span>
          </div>
          <div className="max-h-64 overflow-y-auto pr-1">
            <table className="w-full text-sm">
              <thead className="sticky top-0 bg-gray-800">
                <tr className="text-gray-400">
                  <th className="text-left py-1">Price</th>
                  <th className="text-right py-1">Size</th>
                </tr>
              </thead>
              <tbody>
                {ladderAsks.length === 0 ? (
                  <tr>
                    <td colSpan={2} className="text-gray-500 py-2">
                      No data
                    </td>
                  </tr>
                ) : (
                  ladderAsks.map((row, idx) => (
                    <tr key={`ask-${idx}`} className="border-t border-gray-700/50">
                      <td className="py-1 text-red-300">{fmt(row[0])}</td>
                      <td className="py-1 text-right text-gray-200">{fmt(row[1])}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Bids */}
        <div className="rounded-lg bg-gray-800 border border-gray-700 p-3">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-gray-300">Bids</span>
            <span className="text-[10px] text-gray-500">Top {levels}</span>
          </div>
          <div className="max-h-64 overflow-y-auto pr-1">
            <table className="w-full text-sm">
              <thead className="sticky top-0 bg-gray-800">
                <tr className="text-gray-400">
                  <th className="text-left py-1">Price</th>
                  <th className="text-right py-1">Size</th>
                </tr>
              </thead>
              <tbody>
                {ladderBids.length === 0 ? (
                  <tr>
                    <td colSpan={2} className="text-gray-500 py-2">
                      No data
                    </td>
                  </tr>
                ) : (
                  ladderBids.map((row, idx) => (
                    <tr key={`bid-${idx}`} className="border-t border-gray-700/50">
                      <td className="py-1 text-green-300">{fmt(row[0])}</td>
                      <td className="py-1 text-right text-gray-200">{fmt(row[1])}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Footer */}
      <div className="mt-3 flex items-center justify-between">
        <div className="text-[11px] text-gray-500">Source: {book?.source || "—"}</div>
        <div className="text-[11px] text-gray-500">
          {loading ? "Loading…" : err ? <span className="text-red-400">{err}</span> : ""}
        </div>
      </div>
    </motion.div>
  );
}
