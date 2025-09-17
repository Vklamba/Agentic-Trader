// frontend/src/App.jsx
import React, { useEffect, useMemo, useState } from "react";
import { Outlet } from "react-router-dom";
import Navbar from "./components/Navbar";
import Sidebar from "./components/Sidebar";
import { bootstrapSession } from "./api/api";

export default function App() {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [userId, setUserId] = useState(null);

  // one shared ticker + pending trade preview for the whole app
  const [symbol, setSymbol] = useState("AAPL");
  const [pendingTrade, setPendingTrade] = useState(null);

  // Single bootstrap here (no other component should call /session/bootstrap)
  useEffect(() => {
    let cancelled = false;
    (async () => {
      const existing = localStorage.getItem("user_id") || undefined;
      const res = await bootstrapSession(existing);
      if (!cancelled && res?.user_id) {
        setUserId(res.user_id);
        localStorage.setItem("user_id", res.user_id);
      }
    })();
    return () => { cancelled = true; };
  }, []);

  // Event bridge so “legacy” components that dispatch custom events still work
  useEffect(() => {
    const onSymbolSelected = (e) => {
      const s = (e?.detail?.symbol || "").toUpperCase();
      if (s) setSymbol(s);
    };
    const onTradePreview = (e) => setPendingTrade(e?.detail || null);
    const onPortfolioRefresh = () => {
      // Pages can listen to this to refetch
      window.dispatchEvent(new CustomEvent("hal:portfolioNeedsRefresh"));
    };

    window.addEventListener("hal:symbolSelected", onSymbolSelected);
    window.addEventListener("hal:tradePreview", onTradePreview);
    window.addEventListener("hal:portfolioRefresh", onPortfolioRefresh);

    return () => {
      window.removeEventListener("hal:symbolSelected", onSymbolSelected);
      window.removeEventListener("hal:tradePreview", onTradePreview);
      window.removeEventListener("hal:portfolioRefresh", onPortfolioRefresh);
    };
  }, []);

  const outletContext = useMemo(
    () => ({ userId, symbol, setSymbol, pendingTrade, setPendingTrade }),
    [userId, symbol, pendingTrade]
  );

  return (
    <div className="flex h-screen bg-gradient-to-br from-gray-950 via-gray-900 to-black text-gray-200">
      <Sidebar isOpen={sidebarOpen} />
      <div className="flex-1 flex flex-col overflow-hidden">
        <Navbar toggleSidebar={() => setSidebarOpen((v) => !v)} userId={userId || "guest"} />
        <main className="flex-1 flex flex-col w-full overflow-auto">
          <Outlet context={outletContext} />
        </main>
      </div>
    </div>
  );
}
