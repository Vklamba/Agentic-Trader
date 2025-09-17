import { createContext, useContext, useState } from "react";

const TickerCtx = createContext({ ticker: null, setTicker: () => {} });

export function TickerProvider({ children }) {
  const [ticker, setTicker] = useState(null);
  return <TickerCtx.Provider value={{ ticker, setTicker }}>{children}</TickerCtx.Provider>;
}

export const useTicker = () => useContext(TickerCtx);
