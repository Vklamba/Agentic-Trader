import { Routes, Route, Navigate } from "react-router-dom";
import App from "./App";
import Home from "./pages/Home";
import Watchlists from "./pages/Watchlists";
import Portfolio from "./pages/Portfolio";
import TradesHistory from "./pages/TradesHistory";

export default function AppRoutes() {
  return (
    <Routes>
      <Route element={<App />}>
        <Route index element={<Home />} />
        <Route path="watchlists" element={<Watchlists />} />
        <Route path="portfolio" element={<Portfolio />} />
        <Route path="trades" element={<TradesHistory />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
