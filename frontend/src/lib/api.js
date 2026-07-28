import axios from "axios";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const http = axios.create({ baseURL: API, timeout: 30000 });

export const fetchSignals = async (params = {}) => (await http.get("/signals", { params })).data;
export const fetchSignalById = async (id) => (await http.get(`/signals/${id}`)).data;
export const scanNow = async () => (await http.post("/signals/scan")).data;
export const scanPremium = async () => (await http.post("/signals/scan/premium")).data;
export const scanAstro = async () => (await http.post("/signals/scan/astro")).data;
export const fetchPrices = async () => (await http.get("/prices")).data;
export const fetchStats = async () => (await http.get("/stats")).data;
export const fetchKillZone = async () => (await http.get("/kill-zone")).data;
export const fetchCosmic = async () => (await http.get("/cosmic")).data;
export const fetchHistory = async (days = 14, strategy = null) =>
  (await http.get("/history", { params: strategy ? { days, strategy } : { days } })).data;
export const fetchCandles = async (symbol, interval = "1h", limit = 60) =>
  (await http.get(`/candles/${symbol}`, { params: { interval, limit } })).data;

export const fetchTelegramStatus = async () => (await http.get("/telegram/status")).data;
export const refreshTelegramSubs = async () => (await http.post("/telegram/refresh")).data;
export const sendTelegramTest = async (chat_id) => (await http.post("/telegram/test", { chat_id: chat_id || null })).data;
export const unsubscribeTelegram = async (chat_id) => (await http.post(`/telegram/unsubscribe/${chat_id}`)).data;

export const previewDailyReport = async () => (await http.get("/reports/daily/preview")).data;
export const sendDailyReport = async () => (await http.post("/reports/daily/send")).data;
