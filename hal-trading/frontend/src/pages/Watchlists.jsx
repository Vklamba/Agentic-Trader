// frontend/src/pages/Watchlists.jsx
import { useEffect, useMemo, useState } from "react";
import { useOutletContext } from "react-router-dom";
import {
  getWatchlists,
  createWatchlist,
  renameWatchlist,
  addSymbolToWatchlist,
  removeSymbolFromWatchlist,
  getPrice,
} from "../api/api.js";

export default function Watchlists() {
  const { userId, setSymbol } = useOutletContext();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState("");

  const wlArray = useMemo(() => {
    const obj = data?.watchlists || {};
    return Object.values(obj);
  }, [data]);

  const refresh = async () => {
    if (!userId) return;
    setLoading(true);
    setErr("");
    try {
      const res = await getWatchlists(userId);
      setData(res);
    } catch (e) {
      console.error(e);
      setErr("Could not load watchlists.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [userId]);

  const ensureDefault = async () => {
    if (!userId) return;
    if (wlArray.length === 0) {
      await createWatchlist(userId, "Main");
      await refresh();
    }
  };

  useEffect(() => {
    ensureDefault();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [wlArray.length, userId]);

  return (
    <div className="p-5 bg-gradient-to-br from-gray-900 via-gray-800 to-black rounded-2xl border border-gray-700 w-full text-gray-200 shadow-lg m-6">
      <div className="flex items-center justify-between mb-3">
        <h3 className="font-semibold text-lg text-purple-400">My Watchlists</h3>
        <button
          onClick={async () => {
            const name = prompt("Watchlist name?", "New List");
            if (!name) return;
            await createWatchlist(userId, name);
            await refresh();
          }}
          className="px-3 py-1 rounded bg-purple-600 hover:bg-purple-700"
        >
          + New
        </button>
      </div>

      {!userId ? (
        <div className="text-sm text-yellow-300">Bootstrapping session…</div>
      ) : loading ? (
        <div className="text-sm text-gray-400">Loading…</div>
      ) : err ? (
        <div className="text-sm text-red-400">{err}</div>
      ) : wlArray.length === 0 ? (
        <div className="text-sm text-gray-400">No watchlists yet.</div>
      ) : (
        <div className="grid md:grid-cols-2 gap-4">
          {wlArray.map((wl) => (
            <WatchlistCard key={wl.id} wl={wl} userId={userId} refresh={refresh} setSymbol={setSymbol} />
          ))}
        </div>
      )}
    </div>
  );
}

function WatchlistCard({ wl, userId, refresh, setSymbol }) {
  const [adding, setAdding] = useState("");
  const [prices, setPrices] = useState({}); // {SYM: {price, source}}

  useEffect(() => {
    let active = true;
    const load = async () => {
      const entries = await Promise.all(
        (wl.symbols || []).map(async (s) => {
          try {
            const p = await getPrice(s);
            return [s, { price: p?.price ?? null, source: p?.source || null }];
          } catch {
            return [s, { price: null, source: null }];
          }
        })
      );
      if (active) setPrices(Object.fromEntries(entries));
    };
    load();
    return () => {
      active = false;
    };
  }, [wl.symbols]);

  return (
    <div className="rounded-lg bg-gray-800 border border-gray-700 p-3">
      <div className="flex items-center justify-between">
        <div className="font-semibold">{wl.name}</div>
        <div className="flex gap-2">
          <button
            className="text-xs px-2 py-1 rounded bg-gray-700 hover:bg-gray-600"
            onClick={async () => {
              const newName = prompt("Rename watchlist:", wl.name);
              if (!newName || newName.trim() === wl.name) return;
              await renameWatchlist(userId, wl.id, newName.trim());
              await refresh();
            }}
          >
            Rename
          </button>
        </div>
      </div>

      <div className="mt-3 space-y-1">
        {(wl.symbols || []).length === 0 ? (
          <div className="text-xs text-gray-400">No symbols yet.</div>
        ) : (
          (wl.symbols || []).map((s) => (
            <div key={s} className="flex items-center justify-between border-b border-gray-700/50 py-1">
              <div className="flex items-center gap-3">
                <button
                  className="text-blue-300 hover:text-blue-200 text-sm underline"
                  onClick={() => setSymbol(s)}
                  title="Set active symbol"
                >
                  {s}
                </button>
                <span className="text-xs text-gray-400">{prices[s]?.price != null ? prices[s].price : "—"}</span>
              </div>
              <button
                className="text-xs text-red-300 hover:text-red-200"
                onClick={async () => {
                  await removeSymbolFromWatchlist(userId, wl.id, s);
                  await refresh();
                }}
              >
                remove
              </button>
            </div>
          ))
        )}
      </div>

      <div className="mt-3 flex gap-2">
        <input
          value={adding}
          onChange={(e) => setAdding(e.target.value.toUpperCase())}
          placeholder="Add symbol (AAPL)"
          className="flex-1 text-sm px-2 py-1 rounded bg-gray-900 border border-gray-700"
        />
        <button
          className="text-xs px-3 py-1 rounded bg-green-600 hover:bg-green-700"
          onClick={async () => {
            const sym = adding.trim();
            if (!sym) return;
            try {
              await addSymbolToWatchlist(userId, wl.id, sym);
              setAdding("");
              await refresh();
            } catch (e) {
              alert(e?.response?.data?.detail || "Failed to add symbol.");
            }
          }}
        >
          Add
        </button>
      </div>
    </div>
  );
}
