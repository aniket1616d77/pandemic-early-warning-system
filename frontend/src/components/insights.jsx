// Dashboard panels built only from fields already returned by GET /dashboard/summary.
import { useNavigate } from "react-router-dom";
import { ChevronRight } from "lucide-react";
import { PALETTE } from "./charts";
import { EmptyState, RiskBadge } from "./ui";
import { useFilters } from "../hooks/useFilters";
import { fmtInt, riskStyle } from "../utils/format";

/** Reported cases per disease in the selected period, with each disease's share of the total. */
export function DiseaseBurden({ data, diseaseNames = [] }) {
  // PALETTE follows the order of diseaseNames, so colours match the charts
  const totals = diseaseNames.map((name, i) => ({
    name, colour: PALETTE[i % PALETTE.length], cases: data.reduce((s, row) => s + (row[name] || 0), 0),
  }));
  const all = totals.reduce((s, t) => s + t.cases, 0);
  if (!all) return <EmptyState title="No cases in this selection" />;
  return (
    <div>
      <div className="flex h-3 overflow-hidden rounded-full bg-white/10" aria-hidden="true">
        {totals.map((t) => <div key={t.name} className="h-full origin-left animate-grow" style={{ width: `${(t.cases / all) * 100}%`, backgroundColor: t.colour }} />)}
      </div>
      <ul className="mt-4 grid gap-3 sm:grid-cols-3">
        {totals.map((t) => (
          <li key={t.name} className="rounded-xl border border-white/10 bg-white/[0.03] p-3">
            <div className="flex items-center gap-2 text-xs text-slate-300">
              <span className="h-2 w-2 rounded-full" style={{ backgroundColor: t.colour }} />{t.name}
            </div>
            <div className="mt-1 text-xl font-bold tabular-nums text-white">{fmtInt(t.cases)}</div>
            <div className="text-[11px] text-slate-400">{((t.cases / all) * 100).toFixed(1)}% of reported cases</div>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** One tile per region (already sorted by the API, highest risk first). Opens the regional assessment. */
export function RegionRiskGrid({ regions }) {
  const { setFilter } = useFilters();
  const navigate = useNavigate();
  if (!regions.length) return <EmptyState title="No estimates yet" message="Run the analysis on the AI Predictions page." />;
  const open = (id) => { setFilter({ regionId: String(id) }); navigate("/regional-risk"); };
  return (
    <ul className="grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {regions.map((r) => (
        <li key={r.region_id}>
          <button type="button" onClick={() => open(r.region_id)}
            className="group w-full rounded-xl border border-white/10 bg-white/[0.03] p-3 text-left transition duration-200 hover:-translate-y-0.5 hover:border-cyan-400/40 hover:bg-white/[0.07] focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400/60">
            <div className="flex items-center justify-between gap-2">
              <span className="truncate text-sm font-semibold text-slate-100">{r.region_name}</span>
              <ChevronRight size={15} className="shrink-0 text-slate-500 transition-transform group-hover:translate-x-0.5 group-hover:text-cyan-300" />
            </div>
            <div className="mt-2 flex items-center justify-between gap-2">
              <RiskBadge level={r.risk_level} small />
              <span className="text-xs tabular-nums text-slate-300">{Number(r.risk_score).toFixed(2)}</span>
            </div>
            <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-white/10">
              <div className="h-full origin-left animate-grow rounded-full" style={{ width: `${Math.min(1, r.risk_score) * 100}%`, backgroundColor: riskStyle(r.risk_level).hex }} />
            </div>
            <div className="mt-1.5 truncate text-[11px] text-slate-400">Driven by {r.driving_disease}</div>
          </button>
        </li>
      ))}
    </ul>
  );
}
