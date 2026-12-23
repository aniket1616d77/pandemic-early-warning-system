import { useState } from "react";
import { Cpu, RefreshCw } from "lucide-react";
import FilterBar from "../components/FilterBar";
import { RiskPie } from "../components/charts";
import {
  Card, CardHeader, DataState, ErrorBanner, Field, KindBadge, PageHeader, ProvenanceBanner, RiskBadge, ScoreBar,
  SourceBadge, SuccessBanner,
} from "../components/ui";
import { useAction, useApi } from "../hooks/useApi";
import { useFilters } from "../hooks/useFilters";
import api from "../services/api";
import { fmtDate, fmtInt, fmtScore } from "../utils/format";

function TryPredict() {
  const { regions, diseases } = useFilters();
  const [form, setForm] = useState({ region_id: "", disease_id: "", as_of: "" });
  const [result, setResult] = useState(null);
  const act = useAction();
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));
  const submit = async (e) => {
    e.preventDefault();
    const res = await act.run(() =>
      api.modelPredict({ region_id: Number(form.region_id), disease_id: Number(form.disease_id), as_of: form.as_of || null }));
    if (res) setResult(res);
  };
  return (
    <Card>
      <CardHeader title="Ad-hoc estimate" subtitle="Run the Random Forest on stored data for one region and disease, optionally as of an earlier week. Nothing is saved." />
      <form onSubmit={submit} className="grid grid-cols-1 gap-3 p-4 sm:grid-cols-4">
        <Field label="Region">
          <select required className="input" value={form.region_id} onChange={set("region_id")}>
            <option value="">Select...</option>{regions.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
        </Field>
        <Field label="Disease">
          <select required className="input" value={form.disease_id} onChange={set("disease_id")}>
            <option value="">Select...</option>{diseases.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        </Field>
        <Field label="As of (optional)"><input type="date" className="input" value={form.as_of} onChange={set("as_of")} /></Field>
        <div className="flex items-end"><button className="btn-primary w-full" disabled={act.busy}><Cpu size={16} /> {act.busy ? "Running..." : "Estimate risk"}</button></div>
      </form>
      <div className="px-4 pb-4"><ErrorBanner message={act.error} /></div>
      {result && (
        <div className="border-t border-white/10 p-4 text-sm">
          <div className="flex flex-wrap items-center gap-3">
            <RiskBadge level={result.risk_level} score={result.risk_score} /> <KindBadge kind="MODEL_ESTIMATE" />
            <span className="text-slate-300">{result.region_name} - {result.disease_name} - week of {fmtDate(result.as_of_date)}</span>
          </div>
          <p className="mt-2 text-xs text-slate-400">
            P(low) {fmtScore(result.p_low)} | P(moderate) {fmtScore(result.p_moderate)} | P(high) {fmtScore(result.p_high)} | reported cases {fmtInt(result.reported_cases)}
          </p>
          <p className="mt-1 text-xs text-slate-400">Top indicators: {result.contributors.map((c) => `${c.label} (${c.direction})`).join("; ")}</p>
        </div>
      )}
    </Card>
  );
}

export default function Predictions() {
  const { filters, params, refreshKey, refresh } = useFilters();
  const [risk, setRisk] = useState("");
  const act = useAction();
  const preds = useApi(() => api.predictions({ region_id: params.region_id, disease_id: params.disease_id, risk_level: risk, q: filters.q }),
    [JSON.stringify(params), risk, filters.q, refreshKey]);
  const items = preds.data?.items || [];
  const dist = ["LOW", "MODERATE", "HIGH"].map((n) => ({ name: n, value: items.filter((p) => p.risk_level === n).length }));
  const simulated = items.some((p) => p.input_data_source === "SYNTHETIC_DEMO");

  const rerun = async () => {
    const r = await act.run(() => api.runAnalysis({ generate_alerts: true }),
      (x) => `Analysis refreshed: ${x.predictions_stored} predictions, ${x.anomalies_stored} anomalies, ${x.alerts_created} new alert(s).`);
    if (r) refresh();
  };

  return (
    <>
      <PageHeader title="AI Predictions"
        description="Random Forest outbreak-risk estimates for the latest week of every region and disease. Estimates, not diagnoses."
        actions={<button className="btn-primary" onClick={rerun} disabled={act.busy}><RefreshCw size={16} className={act.busy ? "animate-spin" : ""} /> Re-run analysis</button>} />
      <FilterBar />
      <ErrorBanner message={act.error} />
      <SuccessBanner message={act.message} />
      <ProvenanceBanner simulated={simulated} />
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader title="Latest predictions" subtitle={`${items.length} series`}
            actions={<select className="input !w-auto !py-1.5" value={risk} onChange={(e) => setRisk(e.target.value)} aria-label="Risk filter">
              <option value="">All risk levels</option><option>HIGH</option><option>MODERATE</option><option>LOW</option></select>} />
          <DataState state={preds} isEmpty={preds.data && items.length === 0}
            emptyProps={{ title: "No predictions", message: "Press Re-run analysis (models must be trained)." }}>
            <div className="scroll-thin overflow-x-auto">
              <table className="w-full min-w-[720px]">
                <thead className="bg-white/5"><tr>{["Region", "Disease", "Week", "Cases", "Risk", "Score", "Main indicators", "Data"].map((h) => <th key={h} className="th">{h}</th>)}</tr></thead>
                <tbody className="divide-y divide-white/5">
                  {items.map((p) => (
                    <tr key={p.id} className="hover:bg-white/5">
                      <td className="td font-medium">{p.region_name}</td><td className="td">{p.disease_name}</td>
                      <td className="td">{fmtDate(p.as_of_date)}</td><td className="td tabular-nums">{fmtInt(p.reported_cases)}</td>
                      <td className="td"><RiskBadge level={p.risk_level} small /></td>
                      <td className="td"><ScoreBar value={p.risk_score} level={p.risk_level} /></td>
                      <td className="td max-w-[240px] text-xs text-slate-400">{p.contributors.slice(0, 2).map((c) => c.label).join(", ")}</td>
                      <td className="td"><SourceBadge source={p.input_data_source} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </DataState>
        </Card>
        <Card><CardHeader title="Risk categories" subtitle="Region-disease series" /><div className="p-3"><RiskPie data={dist} unit="series" /></div></Card>
      </div>
      <div className="mt-5"><TryPredict /></div>
    </>
  );
}
