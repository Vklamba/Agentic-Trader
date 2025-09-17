import { Link, useLocation } from "react-router-dom";
import { motion } from "framer-motion";
import { TrendingUp, List, Briefcase, History } from "lucide-react";
import { useEffect, useState } from "react";
import { getStatus } from "../api/api.js";

export default function Sidebar({ isOpen }) {
  const location = useLocation();
  const [status, setStatus] = useState({ alpaca_mode: "-", openai_mode: "-" });

  useEffect(() => {
    (async () => {
      try {
        const res = await getStatus();
        setStatus(res);
      } catch (error) {
        console.error("Failed to fetch status:", error);
      }
    })();
  }, []);

  const links = [
    { to: "/", label: "Trade", icon: <TrendingUp size={18} /> },
    // { to: "/watchlists", label: "Watchlists", icon: <List size={18} /> },
    { to: "/portfolio", label: "Portfolio", icon: <Briefcase size={18} /> },
    { to: "/trades", label: "Trades", icon: <History size={18} /> },
  ];

  return (
    <motion.aside
      initial={{ width: isOpen ? 224 : 72 }}
      animate={{ width: isOpen ? 224 : 72 }}
      transition={{ type: "spring", stiffness: 200, damping: 25 }}
      className="h-screen border-r border-gray-800 bg-gradient-to-b from-gray-900 via-gray-800 to-black p-4 text-gray-300 hidden sm:flex flex-col overflow-hidden"
    >
      {/* Navigation Links */}
      <div className="flex-1">
        {links.map(({ to, label, icon }) => {
          const active = location.pathname === to;
          return (
            <Link
              key={to}
              to={to}
              title={label}
              className={`flex items-center gap-3 px-3 py-2 rounded-lg transition-all duration-300 ${
                active
                  ? "bg-green-900/30 text-green-400 font-medium shadow-md"
                  : "hover:bg-gray-800 hover:text-white"
              }`}
            >
              {icon}
              {isOpen && <span>{label}</span>}
            </Link>
          );
        })}
      </div>

      {/* Status Display */}
      <div className="mt-auto text-xs text-gray-400 space-y-1">
        <div>
          <span className="font-semibold">Alpaca:</span>{" "}
          <span className={status.alpaca_mode === "live" ? "text-green-400" : "text-red-400"}>
            {status.alpaca_mode}
          </span>
        </div>
        <div>
          <span className="font-semibold">OpenAI:</span>{" "}
          <span className={status.openai_mode === "live" ? "text-green-400" : "text-red-400"}>
            {status.openai_mode}
          </span>
        </div>
      </div>
    </motion.aside>
  );
}
