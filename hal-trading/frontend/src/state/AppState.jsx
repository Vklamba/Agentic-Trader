// src/store/AppContext.jsx
import React, { createContext, useContext, useEffect, useMemo, useState } from "react";
import { bootstrapSession, getStatus, getPortfolio } from "../lib/api";

const AppContext = createContext(null);

export function AppProvider({ children }) {
  const [userId, setUserId] = useState(() => localStorage.getItem("hal_user_id") || "guest");
  const [activeTicker, setActiveTicker] = useState("AAPL"); // default; will sync from chat
  const [modes, setModes] = useState({ alpaca_mode: "mock", openai_mode: "mock" });
  const [summary, setSummary] = useState({ cash: 0, total_unrealized: 0, total_equity: 0 });
  const [loadingSummary, setLoadingSummary] = useState(false);

  // bootstrap once
  useEffect(() => {
    (async () => {
      try {
        const uid = await bootstrapSession();
        setUserId(uid);
      } catch {
        // keep fallback
      }
      try {
        const st = await getStatus();
        setModes({
          alpaca_mode: st.alpaca_mode || "mock",
          openai_mode: st.openai_mode || "mock",
        });
      } catch {
        setModes({ alpaca_mode: "mock", openai_mode: "mock" });
      }
    })();
  }, []);

  // load portfolio summary (offline-safe)
  const refreshPortfolio = async () => {
    setLoadingSummary(true);
    try {
      const pf = await getPortfolio(userId, false); // false = don't call broker
      const overall = pf.overall || {};
      setSummary({
        cash: Number(overall.cash || 0),
        total_unrealized: Number(overall.total_unrealized || 0),
        total_equity: Number(overall.total_equity || 0),
      });
    } catch {
      setSummary({ cash: 0, total_unrealized: 0, total_equity: 0 });
    } finally {
      setLoadingSummary(false);
    }
  };

  useEffect(() => {
    if (userId) refreshPortfolio();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [userId]);

  const value = useMemo(
    () => ({
      userId,
      modes,
      summary,
      loadingSummary,
      activeTicker,
      setActiveTicker,     // Use this from Chat/Depth/Order to keep them in sync
      refreshPortfolio,
    }),
    [userId, modes, summary, loadingSummary, activeTicker]
  );

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used within AppProvider");
  return ctx;
}
