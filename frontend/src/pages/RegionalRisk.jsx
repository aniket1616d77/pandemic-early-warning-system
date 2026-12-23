import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { MapPin } from "lucide-react";
import { TrendLine } from "../components/charts";
import {
  Card, CardHeader, DataState, EmptyState, KindBadge, PageHeader, ProvenanceBanner, RiskBadge, ScoreBar, SourceBadge,
} from "../components/ui";
import { useApi } from "../hooks/useApi";
import { useFilters } from "../hooks/useFilters";
import api from "../services/api";
import { fmtDate, fmtDateTime, fmtInt, fmtScore } from "../utils/format";

export default function RegionalRisk() {
  const { regions, filters, setFilter, refreshKey } = useFilters();
  const [regionId, setRegionId] = useState(filters.regionId || "");
  useEffect(() => { if (!regionId && regions.length) setRegionId(String(regions[0].id)); }, [regions, regionId]);
  const pick = (v) => { setRegionId(v); setFilter({ regionId: v }); };

  const a = useApi(() => api.assessment(regionId, { disease_id: filters.diseaseId }), [regionId, filters.diseaseId, refreshKey], { enabled: !!regionId });
  const d = a.data;

  return (
    <>
      <PageHeader title="Regional Risk Assessment"
        description="Select a region to see its estimated outbreak risk, latest observations, anomaly status and the indicators that contributed most." />
      <div className="card mb-5 flex flex-wrap items-end gap-3 p-3 !translate-y-0">
        <div className="min-w-[220px] flex-1">
          <label className="label" htmlFor="rr-region">Region</label>
          <select id="rr-region" className="input" value={regionId} onChange={(e) => pick(e.target.value)}>
            {regions.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
        </div>
        <div className="min-w-[200px]">
          <label className="label" htmlFor="rr-dis">Disease</label>
          <DiseaseSelect />
        </div>
      </div>

      {!regionId ? (
        <EmptyState title="No regions yet" message="Load data on the Dataset Management page first."
          action={<Link className="btn-primary" to="/datasets">Dataset Management</Link>} />
      ) : (
        <DataState state={a} isEmpty={false}>
          {d && (
            <>
              <ProvenanceBanner simulated={d.data_sources.some((s) => s.code === "SYNTHETIC_DEMO")} disclaimer={d.disclaimer} />
              <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
                <Card className="card-pad">
                  <div className="flex items-center gap-2 text-sm text-slate-400"><MapPin size={15} /> {d.region.country}</div>
                  <h2 className="mt-1 text-lg font-bold text-white">{d.region.name}</h2>
                  <div className="mt-3 flex items-center gap-3">
                    {d.overall.has_predictions ? <RiskBadge level={d.overall.risk_level} score={d.overall.risk_score} /> : <span className="text-sm text-slate-400">No analysis run yet</span>}
                    <KindBadge kind="MODEL_ESTIMATE" />
                  </div>
                  <p className="mt-3 text-sm text-slate-300">{d.overall.has_predictions ? d.overall.status_text : "Use Refresh on the AI Predictions page to generate estimates."}</p>
                  {d.overall.driving_disease && <p className="mt-2 text-xs text-slate-400">Driven by: <b>{d.overall.driving_disease}</b></p>}
                  <dl className="mt-4 space-y-1.5 border-t border-white/10 pt-3 text-xs text-slate-400">
                    <div className="flex justify-between"><dt>Population</dt><dd className="text-slate-200">{fmtInt(d.region.population)}</dd></div>
                    <div className="flex justify-between"><dt>Density (per km2)</dt><dd className="text-slate-200">{fmtInt(d.region.population_density)}</dd></div>
                    <div className="flex justify-between"><dt>Last data update</dt><dd className="text-slate-200">{fmtDate(d.last_data_update)}</dd></div>
                    <div className="flex justify-between"><dt>Last analysis run</dt><dd className="text-slate-200">{fmtDateTime(d.last_analysis_run)}</dd></div>
                  </dl>
                  <div className="mt-3 flex flex-wrap gap-1.5">{d.data_sources.map((s) => <SourceBadge key={s.code} source={s.code} />)}</div>
                </Card>

                <div className="space-y-5 lg:col-span-2">
                  {d.diseases.length === 0 && <Card><EmptyState title="No records for this region" /></Card>}
                  {d.diseases.map((x) => (
                    <Card key={x.disease_id}>
                      <CardHeader title={x.disease_name}
                        actions={x.prediction && <RiskBadge level={x.prediction.risk_level} score={x.prediction.risk_score} small />} />
                      <div className="grid grid-cols-2 gap-3 px-5 pt-4 text-sm sm:grid-cols-4">
                        <div>
                          <div className="flex items-center gap-1.5 text-xs text-slate-400">Latest reported cases <KindBadge kind="OBSERVATION" /></div>
                          <div className="mt-1 text-xl font-bold">{fmtInt(x.latest_observation?.reported_cases)}</div>
                          <div className="text-[11px] text-slate-400">{fmtDate(x.latest_observation?.record_date)}</div>
                        </div>
                        <div>
                          <div className="text-xs text-slate-400">Risk score</div>
                          <div className="mt-1">{x.prediction ? <ScoreBar value={x.prediction.risk_score} level={x.prediction.risk_level} /> : "-"}</div>
                          <div className="text-[11px] text-slate-400">model class: {x.prediction?.model_class || "-"}</div>
                        </div>
                        <div>
                          <div className="text-xs text-slate-400">Anomaly status</div>
                          <div className={`mt-1 text-sm font-semibold ${x.anomaly_status.latest_week_flagged ? "text-red-400" : "text-slate-200"}`}>
                            {x.anomaly_status.latest_week_flagged ? "Flagged this week" : "Not flagged"}
                          </div>
                          <div className="text-[11px] text-slate-400">{x.anomaly_status.flags_last_4_weeks} flag(s) in last 4 weeks</div>
                        </div>
                        <div>
                          <div className="text-xs text-slate-400">Class probabilities</div>
                          <div className="mt-1 text-[11px] leading-5 text-slate-300">
                            {x.prediction ? <>Low {fmtScore(x.prediction.p_low)} | Mod {fmtScore(x.prediction.p_moderate)} | High {fmtScore(x.prediction.p_high)}</> : "-"}
                          </div>
                        </div>
                      </div>
                      {x.prediction?.contributors?.length > 0 && (
                        <div className="px-5 pt-3 text-xs text-slate-300">
                          <span className="font-semibold text-slate-200">Contributing indicators: </span>
                          {x.prediction.contributors.map((c) => `${c.label} (${c.direction})`).join("; ")}
                        </div>
                      )}
                      <div className="p-3"><TrendLine data={x.trend} anomalyDates={x.anomaly_dates} height={190} /></div>
                    </Card>
                  ))}
                </div>
              </div>
            </>
          )}
        </DataState>
      )}
    </>
  );
}

function DiseaseSelect() {
  const { diseases, filters, setFilter } = useFilters();
  return (
    <select id="rr-dis" className="input" value={filters.diseaseId} onChange={(e) => setFilter({ diseaseId: e.target.value })}>
      <option value="">All diseases</option>
      {diseases.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
    </select>
  );
}
