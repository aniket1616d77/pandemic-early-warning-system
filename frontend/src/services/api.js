import axios from "axios";

// Dev: "/api" is proxied by Vite to FastAPI. Production/other host: set VITE_API_URL (e.g. http://127.0.0.1:8000/api).
const http = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "/api",
  timeout: 120000, // training / analysis runs can take a few seconds
});

const clean = (params = {}) =>
  Object.fromEntries(Object.entries(params).filter(([, v]) => v !== "" && v !== null && v !== undefined));

const get = (url, params) => http.get(url, { params: clean(params) }).then((r) => r.data);
const post = (url, body, params) => http.post(url, body ?? {}, { params: clean(params) }).then((r) => r.data);
const put = (url, body) => http.put(url, body).then((r) => r.data);
const del = (url, params) => http.delete(url, { params: clean(params) }).then((r) => r.data);

export const api = {
  health: () => get("/health"),
  systemInfo: () => get("/system/info"),
  dashboard: (p) => get("/dashboard/summary", p),
  settings: () => get("/settings"),
  updateSettings: (b) => put("/settings", b),

  regions: (p) => get("/regions", { limit: 500, ...p }),
  createRegion: (b) => post("/regions", b),
  deleteRegion: (id) => del(`/regions/${id}`),
  assessment: (id, p) => get(`/regions/${id}/assessment`, p),

  diseases: () => get("/diseases"),

  records: (p) => get("/disease-records", p),
  createRecord: (b) => post("/disease-records", b),
  updateRecord: (id, b) => put(`/disease-records/${id}`, b),
  deleteRecord: (id) => del(`/disease-records/${id}`),

  predictions: (p) => get("/predictions", p),
  runPredictions: (b) => post("/predictions", b),
  modelPredict: (b) => post("/model/predict", b),
  runAnalysis: (b) => post("/analysis/run", b),

  anomalies: (p) => get("/anomalies", p),
  detectAnomalies: (b) => post("/anomalies/detect", b),

  alerts: (p) => get("/alerts", p),
  createAlert: (b) => post("/alerts", b),
  updateAlert: (id, b) => put(`/alerts/${id}`, b),
  deleteAlert: (id) => del(`/alerts/${id}`),
  markAllRead: () => post("/alerts/mark-all-read"),

  datasets: () => get("/datasets"),
  previewDataset: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return http.post("/datasets/preview", fd).then((r) => r.data);
  },
  uploadDataset: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return http.post("/datasets/upload", fd).then((r) => r.data);
  },
  loadSample: () => post("/datasets/load-sample"),
  deleteDataset: (id) => del(`/datasets/${id}`),

  modelMetrics: () => get("/model/metrics"),
  trainModel: () => post("/model/train"),
};

export default api;
