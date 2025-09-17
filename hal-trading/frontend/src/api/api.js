// frontend/src/api/api.js
import axios from "axios";

const baseURL =
  import.meta.env.VITE_API_URL?.replace(/\/+$/, "") ||
  `${window.location.origin.replace(/\/+$/, "")}/api`;

const api = axios.create({
  baseURL,
  timeout: 15000,
});

// ---- Interceptors (debug logs) ----
api.interceptors.request.use(
  (config) => {
    console.log("%c[API REQUEST]", "color: blue; font-weight: bold;");
    console.log("URL:", `${config.baseURL}${config.url}`);
    console.log("Method:", config.method?.toUpperCase());
    console.log("Params:", config.params);
    console.log("Data:", config.data);
    return config;
  },
  (error) => {
    console.error("%c[API REQUEST ERROR]", "color: red; font-weight: bold;", error);
    return Promise.reject(error);
  }
);

api.interceptors.response.use(
  (response) => {
    console.log("%c[API RESPONSE]", "color: green; font-weight: bold;");
    console.log("URL:", response.config.url);
    console.log("Status:", response.status);
    console.log("Data:", response.data);
    return response;
  },
  (error) => {
    console.error(
      "%c[API RESPONSE ERROR]",
      "color: red; font-weight: bold;",
      error?.response?.data || error
    );
    return Promise.reject(error);
  }
);

// -------------------------
// Session bootstrap
// -------------------------
export const bootstrapSession = async (existing_user_id) => {
  const res = await api.get("/session/bootstrap", { params: { existing_user_id } });
  return res.data; // { user_id }
};

// -------------------------
// Status / Price / Depth
// -------------------------
export const getStatus = async () => (await api.get("/status")).data;

export const getPrice = async (ticker) =>
  (await api.get("/price", { params: { ticker } })).data;

export const getDepth = async (ticker, levels = 10) =>
  (await api.get("/depth", { params: { ticker, levels } })).data;

// -------------------------
// Portfolio
// -------------------------
export const getPortfolio = async (user_id) =>
  (await api.get(`/portfolio/${user_id}`)).data;

// -------------------------
// AI Chat (friendly assistant)
// -------------------------
export const chat = async ({ user_id, message, confirm = false }) =>
  (await api.post("/chat", { user_id, message, confirm })).data;

// -------------------------
// Legacy Trade (compat)
// -------------------------
export const placeTrade = async ({ user_id, message, confirm = false }) =>
  (await api.post("/trade", { user_id, message, confirm })).data;

// -------------------------
// Watchlists
// -------------------------
export const getWatchlists = async (user_id) =>
  (await api.get(`/watchlists/${user_id}`)).data;

export const createWatchlist = async (user_id, name) =>
  (await api.post(`/watchlists/${user_id}`, { name })).data;

export const renameWatchlist = async (user_id, watchlist_id, new_name) =>
  (await api.put(`/watchlists/${user_id}/rename`, { watchlist_id, new_name })).data;

export const addSymbolToWatchlist = async (user_id, watchlist_id, symbol) =>
  (await api.post(`/watchlists/${user_id}/add`, { watchlist_id, symbol })).data;

export const removeSymbolFromWatchlist = async (user_id, watchlist_id, symbol) =>
  (await api.post(`/watchlists/${user_id}/remove`, { watchlist_id, symbol })).data;

// History
export const getHistory = async (user_id) =>
  (await api.get(`/history/${user_id}`)).data;


export default api;
