import { motion } from "framer-motion";
import { useEffect, useState } from "react";
import { getPrice } from "../api/api";
import { useOutletContext } from "react-router-dom";

export default function TradeHeader() {
  const { symbol, setSymbol } = useOutletContext();
  const [price, setPrice] = useState(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState(null);

  useEffect(() => {
    if (!symbol) return;
    const run = async () => {
      try {
        setLoading(true);
        setErr(null);
        const res = await getPrice(symbol);
        setPrice(res?.price ?? null);
      } catch (e) {
        setErr("Failed to fetch price");
        setPrice(null);
      } finally {
        setLoading(false);
      }
    };
    run();
  }, [symbol]);

  return (
    <motion.div
      initial={{ y: -20, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ duration: 0.4, ease: "easeOut" }}
      className="flex flex-col items-center p-5 border-gray-700 bg-gradient-to-r from-gray-900 via-gray-800 to-black text-gray-200 rounded-t-xl"
    >
      <div className="flex flex-col md:flex-row items-center gap-6">
        <input
          type="text"
          value={symbol}
          onChange={(e) => setSymbol(e.target.value.toUpperCase())}
          placeholder="Enter Ticker"
          className="w-48 px-4 py-2 rounded-lg border border-gray-600 bg-gray-800 text-white font-semibold text-lg placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-green-400 focus:border-green-400 transition"
        />
        <div className="text-center">
          {loading ? (
            <p className="text-2xl font-extrabold text-gray-400">Loading...</p>
          ) : err ? (
            <p className="text-red-400 text-sm">{err}</p>
          ) : (
            <p className="text-2xl font-extrabold text-white">
              Price- {price !== null ? `₹${price}` : "N/A"}
            </p>
          )}
        </div>
      </div>
    </motion.div>
  );
}
