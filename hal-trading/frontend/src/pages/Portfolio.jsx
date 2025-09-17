// frontend/src/pages/Portfolio.jsx
import { useEffect, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { getPortfolio } from "../api/api.js";

export default function Portfolio() {
  const { userId } = useOutletContext();
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const load = async () => {
      if (!userId) return;
      setLoading(true);
      setErr("");
      try {
        const res = await getPortfolio(userId);
        setData(res);
      } catch (e) {
        console.error(e);
        setErr("Could not load portfolio.");
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [userId]);

  const pf = data?.portfolio || {};
  const overall = data?.overall || {};
  useEffect(() => {
  const onNeeds = () => load(); // reuse the same loader
  window.addEventListener("hal:portfolioNeedsRefresh", onNeeds);
  return () => window.removeEventListener("hal:portfolioNeedsRefresh", onNeeds);
  // eslint-disable-next-line react-hooks/exhaustive-deps
}, []);

  return (
    <div className="p-6">
      <div className="p-5 bg-gradient-to-br from-gray-900 via-gray-800 to-black rounded-2xl border border-gray-700 text-gray-200 shadow-lg">
        <h3 className="font-semibold text-lg text-cyan-400 mb-3">Portfolio</h3>

        {!userId ? (
          <div className="text-sm text-yellow-300">Bootstrapping session…</div>
        ) : loading ? (
          <div className="text-sm text-gray-400">Loading…</div>
        ) : err ? (
          <div className="text-sm text-red-400">{err}</div>
        ) : (
          <>
            <div className="grid grid-cols-3 gap-3 mb-4">
              <Stat label="Cash" value={overall.cash} prefix="₹" />
              <Stat label="Unrealized P/L" value={overall.total_unrealized} prefix="₹" />
              <Stat label="Total Equity" value={overall.total_equity} prefix="₹" />
            </div>

            <div className="rounded-lg bg-gray-800 border border-gray-700 p-3">
              <table className="w-full text-sm">
                <thead className="text-gray-400">
                  <tr>
                    <th className="text-left py-2">Symbol</th>
                    <th className="text-right py-2">Qty</th>
                    <th className="text-right py-2">Avg Cost</th>
                    <th className="text-right py-2">LTP</th>
                    <th className="text-right py-2">Unrealized</th>
                    <th className="text-right py-2">Pct</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.keys(pf).length === 0 ? (
                    <tr>
                      <td colSpan={6} className="text-center text-gray-500 py-3">
                        No positions.
                      </td>
                    </tr>
                  ) : (
                    Object.entries(pf).map(([sym, row]) => (
                      <tr key={sym} className="border-t border-gray-700/50">
                        <td className="py-2">{sym}</td>
                        <td className="py-2 text-right">{row.qty}</td>
                        <td className="py-2 text-right">{fmt(row.avg_cost)}</td>
                        <td className="py-2 text-right">{fmt(row.latest)}</td>
                        <td className="py-2 text-right">{fmt(row.unrealized)}</td>
                        <td className="py-2 text-right">{row.pct == null ? "—" : `${row.pct}%`}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function Stat({ label, value, prefix = "" }) {
  return (
    <div className="rounded-lg bg-gray-800 border border-gray-700 p-3">
      <div className="text-xs text-gray-400">{label}</div>
      <div className="text-xl font-semibold">
        {value == null ? "—" : `${prefix}${Number(value).toLocaleString(undefined, { maximumFractionDigits: 2 })}`}
      </div>
    </div>
  );
}

const fmt = (n) =>
  n == null ? "—" : Number(n).toLocaleString(undefined, { maximumFractionDigits: 2 });
