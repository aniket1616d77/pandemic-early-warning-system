// Small pure helpers (unit-tested in format.test.js).

export const fmtInt = (n) =>
  n === null || n === undefined || Number.isNaN(Number(n)) ? "-" : Number(n).toLocaleString("en-IN");

export const fmtScore = (n, digits = 2) =>
  n === null || n === undefined || Number.isNaN(Number(n)) ? "-" : Number(n).toFixed(digits);

export const fmtPct = (n, digits = 1) =>
  n === null || n === undefined || Number.isNaN(Number(n)) ? "-" : `${(Number(n) * 100).toFixed(digits)}%`;

/** "2024-12-23" -> "23 Dec 2024". Parses as a local calendar date (no timezone shift). */
export function fmtDate(value) {
  if (!value) return "-";
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(value));
  if (!m) return String(value);
  const d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  return d.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });
}

/** ISO timestamp from the API (UTC, no 'Z') -> local date + time. */
export function fmtDateTime(value) {
  if (!value) return "-";
  const iso = /Z|[+-]\d{2}:?\d{2}$/.test(value) ? value : `${value}Z`;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(value);
  return d.toLocaleString("en-GB", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

export const shortDate = (value) => {
  if (!value) return "";
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(value));
  if (!m) return String(value);
  const d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  return d.toLocaleDateString("en-GB", { month: "short", year: "2-digit" });
};

export const RISK_STYLES = {
  HIGH: { text: "text-red-300", bg: "bg-red-500/15", ring: "ring-red-400/40", dot: "bg-red-400", hex: "#dc2626" },
  MODERATE: { text: "text-amber-300", bg: "bg-amber-500/15", ring: "ring-amber-400/40", dot: "bg-amber-400", hex: "#d97706" },
  LOW: { text: "text-emerald-300", bg: "bg-emerald-500/15", ring: "ring-emerald-400/40", dot: "bg-emerald-400", hex: "#059669" },
};

export const riskStyle = (level) => RISK_STYLES[level] || RISK_STYLES.LOW;

/** Pull a readable message out of an axios error / FastAPI response. */
export function errorMessage(err) {
  const data = err?.response?.data;
  if (data?.errors?.length) return data.errors.map((e) => `${e.field}: ${e.message}`).join("; ");
  if (typeof data?.detail === "string") return data.detail;
  if (Array.isArray(data?.detail)) return data.detail.map((d) => d.msg).join("; ");
  if (err?.code === "ERR_NETWORK" || (!err?.response && err?.request))
    return "Cannot reach the backend API. Is it running on http://127.0.0.1:8000 ?";
  return err?.message || "Something went wrong.";
}

export const SOURCE_BADGES = {
  SYNTHETIC_DEMO: { label: "Simulated demo data", cls: "bg-violet-500/15 text-violet-300 ring-violet-400/30" },
  UPLOADED: { label: "Uploaded data", cls: "bg-sky-500/15 text-sky-300 ring-sky-400/30" },
  MANUAL: { label: "Manual entry", cls: "bg-white/10 text-slate-300 ring-white/15" },
};

export const sourceBadge = (code) =>
  SOURCE_BADGES[code] || { label: code || "Unknown source", cls: "bg-white/10 text-slate-300 ring-white/15" };
