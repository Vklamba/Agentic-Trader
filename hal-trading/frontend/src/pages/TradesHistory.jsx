// frontend/src/pages/TradesHistory.jsx
import { useEffect, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { getHistory } from "../api/api.js";

export default function TradesHistory() {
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
        const res = await getHistory(userId);
        setData(res);
      } catch (e) {
        console.error(e);
        setErr("Could not load history.");
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [userId]);

  useEffect(() => {
  const onNeeds = () => load();
  window.addEventListener("hal:portfolioNeedsRefresh", onNeeds);
  return () => window.removeEventListener("hal:portfolioNeedsRefresh", onNeeds);
  // eslint-disable-next-line react-hooks/exhaustive-deps
}, []);
  const trades = data?.trades || [];

  return (
    <div className="p-6 grid lg:grid-cols-2 gap-6">
      <div className="p-5 bg-gradient-to-br from-gray-900 via-gray-800 to-black rounded-2xl border border-gray-700 text-gray-200 shadow-lg">
        <h3 className="font-semibold text-lg text-amber-400 mb-3">Trade History</h3>
        {!userId ? (
          <div className="text-sm text-yellow-300">Bootstrapping session…</div>
        ) : loading ? (
          <div className="text-sm text-gray-400">Loading…</div>
        ) : err ? (
          <div className="text-sm text-red-400">{err}</div>
        ) : trades.length === 0 ? (
          <div className="text-sm text-gray-400">No trades yet.</div>
        ) : (
          <div className="rounded-lg bg-gray-800 border border-gray-700 p-3">
            <table className="w-full text-sm">
              <thead className="text-gray-400">
                <tr>
                  <th className="text-left py-2">Time</th>
                  <th className="text-left py-2">Side</th>
                  <th className="text-left py-2">Ticker</th>
                  <th className="text-right py-2">Qty</th>
                  <th className="text-right py-2">Type</th>
                  <th className="text-right py-2">Req Price</th>
                  <th className="text-right py-2">Fill</th>
                </tr>
              </thead>
              <tbody>
                {trades.map((t, i) => (
                  <tr key={i} className="border-t border-gray-700/50">
                    <td className="py-2">{fmtTime(t.timestamp)}</td>
                    <td className="py-2">{t.side}</td>
                    <td className="py-2">{t.ticker}</td>
                    <td className="py-2 text-right">{t.quantity}</td>
                    <td className="py-2 text-right">{t.order_type}</td>
                    <td className="py-2 text-right">{fmtNum(t.price_requested)}</td>
                    <td className="py-2 text-right">{fmtNum(t.filled_price)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="p-5 bg-gradient-to-br from-gray-900 via-gray-800 to-black rounded-2xl border border-gray-700 text-gray-200 shadow-lg">
        <h3 className="font-semibold text-lg text-blue-300 mb-3">Chat (last 30)</h3>
        <div className="space-y-2 max-h-[520px] overflow-y-auto pr-1">
          {(data?.chat || []).slice(-30).map((m, i) => (
            <div key={i} className={`text-sm ${m.role === "user" ? "text-white" : "text-gray-300"}`}>
              <span className="font-semibold">{m.role === "user" ? "You" : "HAL"}:</span>{" "}
              <span>{m.content}</span>
            </div>
          ))}
          {!data?.chat?.length && <div className="text-sm text-gray-400">No chat yet.</div>}
        </div>
      </div>
    </div>
  );
}

const fmtNum = (n) => (n == null ? "—" : Number(n).toLocaleString(undefined, { maximumFractionDigits: 2 }));
const fmtTime = (ts) =>
  ts ? new Date(ts * 1000).toLocaleString() : "—";
