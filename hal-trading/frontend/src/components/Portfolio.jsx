import { motion } from "framer-motion";
import { useEffect, useState } from "react";
import { getPortfolio } from "../api/api";
import { useApp } from "../context/AppContext";
import { useAppState } from "../state/AppState";
export default function Portfolio() {
  const { userId } = useAppState();
  const [portfolio, setPortfolio] = useState({});
  const [overall, setOverall] = useState({});
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    async function load() {
      if (!userId) return;
      try {
        setLoading(true);
        const res = await getPortfolio(userId);
        if (!active) return;
        setPortfolio(res.portfolio || {});
        setOverall(res.overall || {});
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, [userId]);

  const symbols = Object.keys(portfolio);

  return (
    <motion.div
      initial={{ y: 40, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ duration: 0.5, ease: "easeOut" }}
      className="flex-1 h-full w-full p-5 bg-gradient-to-br from-gray-950 via-gray-900 to-black text-gray-200 overflow-auto"
    >
      <h3 className="font-semibold mb-5 text-xl text-blue-400">📂 My Portfolio</h3>

      {loading ? (
        <p className="text-gray-400">Loading…</p>
      ) : (
        <>
          <div className="grid grid-cols-5 text-sm font-semibold border-b border-gray-700 pb-2 mb-2 text-gray-300">
            <span>Symbol</span>
            <span className="text-right">Qty</span>
            <span className="text-right">Avg Cost</span>
            <span className="text-right">Latest</span>
            <span className="text-right">Unrealized</span>
          </div>

          {symbols.length > 0 ? (
            symbols.map((s, i) => {
              const row = portfolio[s] || {};
              return (
                <div
                  key={s}
                  className={`grid grid-cols-5 py-2 px-2 text-sm rounded-md ${i % 2 === 0 ? "bg-gray-800/40" : "bg-gray-800/20"}`}
                >
                  <span className="font-medium text-gray-200">{s}</span>
                  <span className="text-right">{row.qty}</span>
                  <span className="text-right">₹{row.avg_cost ?? "-"}</span>
                  <span className="text-right">₹{row.latest ?? "-"}</span>
                  <span className={`text-right font-medium ${(row.unrealized || 0) >= 0 ? "text-green-400" : "text-red-400"}`}>
                    ₹{row.unrealized ?? 0}
                  </span>
                </div>
              );
            })
          ) : (
            <p className="text-gray-400 mt-2">No holdings.</p>
          )}

          {overall && (
            <div className="mt-6 border-t border-gray-700 pt-4 text-sm text-gray-300 space-y-1">
              <p>Cash: ₹{overall.cash}</p>
              <p>Total Unrealized: ₹{overall.total_unrealized}</p>
              <p>Total Equity: ₹{overall.total_equity}</p>
            </div>
          )}
        </>
      )}
    </motion.div>
  );
}
