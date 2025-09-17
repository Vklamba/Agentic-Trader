import TradeHeader from "../components/TradeHeader";
import PlaceOrder from "../components/PlaceOrder";
import MarketDepth from "../components/MarketDepth";
import AITradingAssistant from "../components/AITradingAssistant";
import { motion } from "framer-motion";
// (layout unchanged)
export default function Trade() {
  return (
    <div className="w-full h-full flex flex-col overflow-hidden">
      <TradeHeader />
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, ease: "easeOut" }}
        className="flex-1 p-5 grid grid-cols-1 lg:grid-cols-3 gap-5 overflow-y-auto"
      >
        <PlaceOrder />
        <MarketDepth />
        <AITradingAssistant />
      </motion.div>
    </div>
  );
}
