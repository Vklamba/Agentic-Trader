// src/components/SummaryBar.jsx
import React from "react";
import { useApp } from "../store/AppContext";

function formatINR(n) {
  if (n === null || n === undefined) return "₹0";
  try {
    return new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 2 }).format(n);
  } catch {
    return `₹${Number(n).toFixed(2)}`;
  }
}

export default function SummaryBar() {
  const { summary, loadingSummary, modes, refreshPortfolio } = useApp();

  return (
    <div className="w-full grid grid-cols-1 md:grid-cols-4 gap-3">
      <div className="rounded-2xl p-4 shadow bg-white/70">
        <div className="text-sm opacity-70">Cash</div>
        <div className="text-xl font-semibold">{loadingSummary ? "…" : formatINR(summary.cash)}</div>
      </div>
      <div className="rounded-2xl p-4 shadow bg-white/70">
        <div className="text-sm opacity-70">Unrealized P/L</div>
        <div className={`text-xl font-semibold ${summary.total_unrealized >= 0 ? "text-green-600" : "text-red-600"}`}>
          {loadingSummary ? "…" : formatINR(summary.total_unrealized)}
        </div>
      </div>
      <div className="rounded-2xl p-4 shadow bg-white/70">
        <div className="text-sm opacity-70">Total Equity</div>
        <div className="text-xl font-semibold">{loadingSummary ? "…" : formatINR(summary.total_equity)}</div>
      </div>
      <div className="rounded-2xl p-4 shadow bg-white/70 flex items-center justify-between">
        <div className="text-sm leading-5">
          <div>Alpaca: <span className="font-medium">{modes.alpaca_mode}</span></div>
          <div>OpenAI: <span className="font-medium">{modes.openai_mode}</span></div>
        </div>
        <button
          className="px-3 py-1 rounded-xl border hover:bg-black/5 transition text-sm"
          onClick={refreshPortfolio}
          title="Refresh balances"
        >
          ↻ Refresh
        </button>
      </div>
    </div>
  );
}
