// frontend/src/pages/Home.jsx
import AITradingAssistant from "../components/AITradingAssistant.jsx";
import MarketDepth from "../components/MarketDepth.jsx";
import PlaceOrder from "../components/PlaceOrder.jsx";

export default function Home() {
  return (
    <div className="p-4 md:p-6 lg:p-8 grid grid-cols-1 lg:grid-cols-2 gap-6">
      <div className="flex flex-col gap-6">
        <AITradingAssistant />
        <PlaceOrder />
      </div>
      <div>
        <MarketDepth />
      </div>
    </div>
  );
}
