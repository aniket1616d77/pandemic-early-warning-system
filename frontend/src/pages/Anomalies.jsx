import { useEffect, useState } from "react";
import { ShieldAlert } from "lucide-react";
import FilterBar from "../components/FilterBar";
import { AnomalyChart } from "../components/charts";
import {
  Card, CardHeader, DataState, ErrorBanner, PageHeader, Pagination, ProvenanceBanner, ScoreBar, SourceBadge, SuccessBanner,
} from "../components/ui";
import { useAction, useApi } from "../hooks/useApi";
import { useFilters } from "../hooks/useFilters";
import api from "../services/api";
import { fmtDate, fmtInt, fmtScore } from "../utils/format";

const PAGE = 20;
const TYPE_LABEL = { ABNORMAL_INCREASE: "Abnormal increase", ABNORMAL_DECREASE: "Abnormal decrease" };

export default function Anomalies() {
  const { filters, params, refreshKey, refresh } = useFilters();
  const [type, setType] = useState("");
  const [offset, setOffset] = useState(0);
  useEffect(() => { setOffset(0); }, [filters]);
  const act = useAction();
  const list = useApi(() => api.anomalies({ ...params, anomaly_type: type, q: filters.q, limit: PAGE, offset }),
    [JSON.stringify(params), type, filters.q, offset, refreshKey]);
  const summary = useApi(() => api.dashboard(params), [JSON.stringify(params), refreshKey]);
  const items = list.data?.items || [];

  const detect = async () => {
    const r = await act.run(() => api.detectAnomalies({}), (x) => `Detection complete: ${x.anomalies_stored} anomalies stored.`);
    if (r) refresh();
  };

  return (
    <>
      <PageHeader title="Anomaly Detection"
        description="Isolation Forest flags weeks whose growth, deviation from baseline or difference from peer regions is unusual. A flag means 'worth a look', not 'outbreak'."
        actions={<button className="btn-primary" onClick={detect} disabled={act.busy}><ShieldAlert size={16} /> {act.busy ? "Detecting..." : "Run detection"}</button>} />
      <FilterBar />
      <ErrorBanner message={act.error} />
      <SuccessBanner message={act.message} />
      <ProvenanceBanner simulated={summary.data?.simulated_data_in_use} />
      <Card>
        <CardHeader title="Anomaly score vs cases" subtitle="Red dots are weeks with at least one flagged series in the selection" />
        <DataState state={summary} isEmpty={summary.data && summary.data.anomaly_series.length === 0} emptyProps={{ title: "No data" }}>
          <div className="p-3"><AnomalyChart data={summary.data?.anomaly_series || []} /></div>
        </DataState>
      </Card>
      <Card className="mt-5">
        <CardHeader title="Detected anomalies" subtitle={list.data ? `${fmtInt(list.data.total)} stored in the database` : ""}
          actions={<select className="input !w-auto !py-1.5" value={type} onChange={(e) => { setType(e.target.value); setOffset(0); }} aria-label="Type">
            <option value="">All types</option><option value="ABNORMAL_INCREASE">Abnormal increase</option><option value="ABNORMAL_DECREASE">Abnormal decrease</option></select>} />
        <DataState state={list} isEmpty={list.data && items.length === 0}
          emptyProps={{ title: "No anomalies found", message: "Nothing matches the filters, or detection has not been run." }}>
          <div className="scroll-thin overflow-x-auto">
            <table className="w-full min-w-[720px]">
              <thead className="bg-white/5"><tr>{["Week", "Region", "Disease", "Type", "Score", "Cases", "z-score", "4-wk growth", "Data"].map((h) => <th key={h} className="th">{h}</th>)}</tr></thead>
              <tbody className="divide-y divide-white/5">
                {items.map((a) => (
                  <tr key={a.id} className="hover:bg-white/5">
                    <td className="td">{fmtDate(a.record_date)}</td><td className="td font-medium">{a.region_name}</td><td className="td">{a.disease_name}</td>
                    <td className="td"><span className={a.anomaly_type === "ABNORMAL_INCREASE" ? "font-medium text-red-400" : "text-slate-300"}>{TYPE_LABEL[a.anomaly_type]}</span></td>
                    <td className="td"><ScoreBar value={a.anomaly_score} level={a.anomaly_score > 0.7 ? "HIGH" : "MODERATE"} /></td>
                    <td className="td tabular-nums">{fmtInt(a.observed_cases)}</td><td className="td tabular-nums">{fmtScore(a.zscore)}</td>
                    <td className="td tabular-nums">{a.growth_4w === null ? "-" : `${(a.growth_4w * 100).toFixed(0)}%`}</td>
                    <td className="td"><SourceBadge source={a.input_data_source} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination total={list.data?.total || 0} limit={PAGE} offset={offset} onChange={setOffset} />
        </DataState>
      </Card>
    </>
  );
}
