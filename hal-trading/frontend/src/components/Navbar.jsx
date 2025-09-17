import { Search, Menu } from "lucide-react";
import { motion } from "framer-motion";
import { useEffect, useState } from "react";
import { getPortfolio } from "../api/api";

export default function Navbar({ toggleSidebar, userId = "guest" }) {
  const [overall, setOverall] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const run = async () => {
      try {
        setLoading(true);
        if (userId) {
          const res = await getPortfolio(userId);
          setOverall(res?.overall || null);
        }
      } finally {
        setLoading(false);
      }
    };
    run();
  }, [userId]);

  return (
    <motion.nav
      initial={{ y: -60, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ duration: 0.6, ease: "easeOut" }}
      className="flex items-center justify-between p-4 border-b border-gray-800 bg-gradient-to-r from-gray-900 via-gray-800 to-black text-white sticky top-0 z-50"
    >
      <div className="flex items-center gap-4 w-full md:w-auto">
        <button onClick={toggleSidebar} className="sm:hidden p-2 rounded-md bg-gray-800 hover:bg-gray-700 transition-colors">
          <Menu size={20} />
        </button>
        <span className="font-bold text-xl tracking-wide text-green-400 hover:text-green-300 transition-colors cursor-pointer">
          Agentic Trader
        </span>
        <div className="hidden md:flex ml-6 items-center border border-gray-700 bg-gray-800 rounded-lg px-3 py-1 w-96 hover:border-green-400 transition-colors">
          <Search size={18} className="text-gray-400" />
          <input
            type="text"
            placeholder="Search stocks, ETFs... (e.g., TATA, Tata Motors)"
            className="ml-2 outline-none bg-transparent text-sm w-full text-gray-200 placeholder-gray-500"
          />
        </div>
      </div>

      <div className="flex items-center gap-6">
        <span className="text-green-400 font-medium bg-green-900/30 px-3 py-1 rounded-full animate-pulse">● Live Trading</span>
        <div className="text-right hidden sm:block">
          {loading ? (
            <p className="text-gray-400">Loading...</p>
          ) : !overall ? (
            <p className="text-gray-400">—</p>
          ) : (
            <div className="text-xs space-y-0.5">
              <p><span className="font-semibold text-gray-100">Cash:</span> ₹{overall.cash?.toLocaleString("en-IN")}</p>
              <p>
                <span className="font-semibold text-gray-100">Unrealized P/L:</span>{" "}
                <span className={overall.total_unrealized >= 0 ? "text-green-400" : "text-red-400"}>
                  ₹{overall.total_unrealized?.toLocaleString("en-IN")}
                </span>
              </p>
              <p><span className="font-semibold text-gray-100">Total Equity:</span> ₹{overall.total_equity?.toLocaleString("en-IN")}</p>
            </div>
          )}
        </div>
        <div className="w-10 h-10 rounded-full bg-gradient-to-tr from-green-500 to-green-700 flex items-center justify-center text-white font-bold shadow-lg hover:scale-105 transition-transform cursor-pointer">
          👤
        </div>
      </div>
    </motion.nav>
  );
}
