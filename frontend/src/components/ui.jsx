import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { AlertCircle, AlertTriangle, CheckCircle2, FlaskConical, Inbox, Loader2, ShieldCheck, X } from "lucide-react";
import { useCountUp } from "../hooks/useMotion";
import { fmtDateTime, fmtInt, riskStyle, sourceBadge } from "../utils/format";

export function Card({ children, className = "" }) {
  return <section className={`card ${className}`}>{children}</section>;
}

export function CardHeader({ title, subtitle, actions }) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-2 border-b border-white/10 px-4 py-3 sm:px-5">
      <div>
        <h3 className="text-sm font-semibold text-slate-100">{title}</h3>
        {subtitle && <p className="mt-0.5 text-xs text-slate-400">{subtitle}</p>}
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </div>
  );
}

export function PageHeader({ title, description, actions }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="gradient-text w-fit text-2xl font-bold sm:text-3xl">{title}</h1>
        {description && <p className="mt-1.5 max-w-3xl text-sm leading-relaxed text-slate-400">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

const TONES = {
  blue: { glow: "from-blue-500/25", icon: "from-blue-500 to-indigo-600" },
  teal: { glow: "from-cyan-500/25", icon: "from-cyan-500 to-blue-600" },
  violet: { glow: "from-violet-500/25", icon: "from-violet-500 to-purple-700" },
  red: { glow: "from-red-500/25", icon: "from-red-500 to-rose-700" },
  amber: { glow: "from-amber-500/25", icon: "from-amber-500 to-orange-600" },
  slate: { glow: "from-slate-400/20", icon: "from-slate-500 to-slate-700" },
};

/** Counts up to a numeric value. Missing values render through `format` unchanged. */
export function AnimatedNumber({ value, format = fmtInt, integer = true }) {
  const numeric = value !== null && value !== undefined && !Number.isNaN(Number(value));
  const current = useCountUp(numeric ? Number(value) : 0);
  if (!numeric) return format(value);
  return (
    <>
      <span aria-hidden="true">{format(integer ? Math.round(current) : current)}</span>
      <span className="sr-only">{format(value)}</span>
    </>
  );
}

export function KpiCard({ label, value, icon: Icon, tone = "slate", hint }) {
  const t = TONES[tone] || TONES.slate;
  return (
    <div className={`card flex items-center gap-4 bg-gradient-to-br ${t.glow} to-transparent p-4 sm:p-5`}>
      <div className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br text-white shadow-lg ${t.icon}`}>
        {Icon && <Icon size={22} />}
      </div>
      <div className="min-w-0">
        <div className="text-3xl font-bold leading-tight tabular-nums text-white">
          <AnimatedNumber value={value} />
        </div>
        <div className="truncate text-xs font-medium text-slate-300">{label}</div>
        {hint && <div className="truncate text-[11px] text-slate-400">{hint}</div>}
      </div>
    </div>
  );
}

export function Spinner({ size = 18, className = "" }) {
  return <Loader2 size={size} className={`animate-spin text-cyan-300 ${className}`} aria-label="Loading" />;
}

export function Loading({ label = "Loading..." }) {
  return (
    <div className="space-y-3 p-4" role="status">
      <span className="sr-only">{label}</span>
      <div className="skeleton h-4 w-1/3" />
      <div className="skeleton h-40 w-full" />
      <div className="skeleton h-4 w-5/6" />
      <div className="skeleton h-4 w-2/3" />
    </div>
  );
}

export function ErrorBanner({ message, onRetry }) {
  if (!message) return null;
  return (
    <div className="flex items-start gap-3 rounded-lg border border-red-400/30 bg-red-500/10 p-3 text-sm text-red-200" role="alert">
      <AlertTriangle size={18} className="mt-0.5 shrink-0" />
      <div className="flex-1">{message}</div>
      {onRetry && (
        <button className="btn-secondary !py-1 text-xs" onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  );
}

export function SuccessBanner({ message }) {
  if (!message) return null;
  return (
    <div className="flex items-start gap-3 rounded-lg border border-emerald-400/30 bg-emerald-500/10 p-3 text-sm text-emerald-200" role="status">
      <CheckCircle2 size={18} className="mt-0.5 shrink-0" />
      <div>{message}</div>
    </div>
  );
}

export function EmptyState({ title = "No data to show", message, action }) {
  return (
    <div className="flex flex-col items-center justify-center px-4 py-12 text-center">
      <Inbox size={34} className="mb-2 text-slate-300" />
      <div className="text-sm font-semibold text-slate-200">{title}</div>
      {message && <p className="mt-1 max-w-md text-sm text-slate-400">{message}</p>}
      {action && <div className="mt-3">{action}</div>}
    </div>
  );
}

/** Shows loading / error / empty states and renders children once data is ready. */
export function DataState({ state, isEmpty, emptyProps, children }) {
  if (state.loading && !state.data) return <Loading />;
  if (state.error) return <div className="p-4"><ErrorBanner message={state.error} onRetry={state.reload} /></div>;
  if (isEmpty) return <EmptyState {...emptyProps} />;
  return children;
}

const RISK_ICONS = { HIGH: AlertTriangle, MODERATE: AlertCircle, LOW: ShieldCheck };

export function RiskBadge({ level, score, small = false }) {
  const s = riskStyle(level);
  const Icon = RISK_ICONS[level] || ShieldCheck;
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 ${small ? "py-0.5 text-[11px]" : "py-1 text-xs"} font-semibold ring-1 ring-inset ${s.bg} ${s.text} ${s.ring}`}
    >
      {level === "HIGH" && (
        <span className="relative flex h-1.5 w-1.5">
          <span className={`absolute inline-flex h-full w-full animate-ping rounded-full opacity-75 ${s.dot}`} />
          <span className={`relative inline-flex h-1.5 w-1.5 rounded-full ${s.dot}`} />
        </span>
      )}
      <Icon size={small ? 11 : 13} aria-hidden="true" />
      {level}
      {score !== undefined && score !== null && <span className="font-normal opacity-80">{Number(score).toFixed(2)}</span>}
    </span>
  );
}

export function SourceBadge({ source }) {
  const b = sourceBadge(source);
  return (
    <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset ${b.cls}`}>
      {source === "SYNTHETIC_DEMO" && <FlaskConical size={11} className="mr-1" />}
      {b.label}
    </span>
  );
}

export function KindBadge({ kind }) {
  const map = {
    OBSERVATION: "bg-sky-500/15 text-sky-300 ring-sky-400/30",
    MODEL_ESTIMATE: "bg-indigo-500/15 text-indigo-300 ring-indigo-400/30",
  };
  const label = { OBSERVATION: "Observation", MODEL_ESTIMATE: "Model estimate" }[kind] || kind;
  return (
    <span className={`inline-flex rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide ring-1 ring-inset ${map[kind] || "bg-white/10 text-slate-300 ring-white/15"}`}>
      {label}
    </span>
  );
}

export function ProvenanceBanner({ simulated, disclaimer }) {
  if (!simulated && !disclaimer) return null;
  return (
    <div className="mb-4 flex items-start gap-3 rounded-lg border border-violet-400/30 bg-violet-500/10 p-3 text-xs text-violet-200">
      <FlaskConical size={16} className="mt-0.5 shrink-0" />
      <div>
        {simulated && (
          <p className="font-semibold">
            The data currently loaded includes SIMULATED demonstration data. It is not real surveillance data.
          </p>
        )}
        <p className={simulated ? "mt-0.5 text-violet-300" : ""}>
          {disclaimer ||
            "Case counts are observations from the stored data set; risk levels, scores and anomaly flags are model estimates. This is a research prototype: it does not diagnose disease or predict pandemics with certainty."}
        </p>
      </div>
    </div>
  );
}

export function ScoreBar({ value, level }) {
  const s = riskStyle(level);
  const pct = Math.max(0, Math.min(1, Number(value) || 0)) * 100;
  return (
    <div className="flex items-center gap-2">
      <div className="h-2 w-24 overflow-hidden rounded-full bg-white/10">
        <div className="h-full origin-left animate-grow rounded-full" style={{ width: `${pct}%`, backgroundColor: s.hex }} />
      </div>
      <span className="w-9 text-right text-xs tabular-nums text-slate-300">{Number(value).toFixed(2)}</span>
    </div>
  );
}

export function Modal({ open, title, onClose, children, width = "max-w-lg" }) {
  // stay mounted briefly after `open` turns false so the exit animation can play
  const [mounted, setMounted] = useState(open);
  useEffect(() => {
    if (open) {
      setMounted(true);
      return undefined;
    }
    const t = setTimeout(() => setMounted(false), 160);
    return () => clearTimeout(t);
  }, [open]);

  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open && !mounted) return null;
  // portal: transformed / blurred ancestors must not trap the fixed overlay
  return createPortal(
    <div
      className={`fixed inset-0 z-50 flex items-center justify-center bg-navy-950/70 p-4 backdrop-blur-sm ${open ? "animate-fade-in" : "pointer-events-none animate-fade-out"}`}
      onMouseDown={onClose}
    >
      <div
        className={`scroll-thin w-full ${width} max-h-[90vh] overflow-y-auto rounded-2xl border border-white/10 bg-navy-800 shadow-2xl shadow-indigo-950/60 ${open ? "animate-pop-in" : "animate-pop-out"}`}
        onMouseDown={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-label={title}
      >
        <div className="flex items-center justify-between border-b border-white/10 px-5 py-3">
          <h3 className="text-base font-semibold text-white">{title}</h3>
          <button type="button" className="btn-ghost !p-1.5" onClick={onClose} aria-label="Close">
            <X size={18} />
          </button>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>,
    document.body,
  );
}

export function Field({ label, children, hint }) {
  return (
    <label className="block">
      <span className="label">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-[11px] text-slate-400">{hint}</span>}
    </label>
  );
}

export function Pagination({ total, limit, offset, onChange }) {
  if (!total) return null;
  const page = Math.floor(offset / limit) + 1;
  const pages = Math.max(1, Math.ceil(total / limit));
  return (
    <div className="flex items-center justify-between border-t border-white/10 px-4 py-2.5 text-xs text-slate-400">
      <span>
        {offset + 1}-{Math.min(offset + limit, total)} of {total.toLocaleString("en-IN")}
      </span>
      <div className="flex items-center gap-2">
        <button className="btn-secondary !px-2.5 !py-1" disabled={page <= 1} onClick={() => onChange(Math.max(0, offset - limit))}>
          Previous
        </button>
        <span>
          Page {page} / {pages}
        </span>
        <button className="btn-secondary !px-2.5 !py-1" disabled={page >= pages} onClick={() => onChange(offset + limit)}>
          Next
        </button>
      </div>
    </div>
  );
}

export const Timestamp = ({ value, prefix = "" }) => (
  <span className="text-xs text-slate-400">
    {prefix}
    {fmtDateTime(value)}
  </span>
);
