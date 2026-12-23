import { CheckCircle2, XCircle } from "lucide-react";
import { Card, CardHeader, DataState, PageHeader } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { useFilters } from "../hooks/useFilters";
import api from "../services/api";
import { fmtDateTime, fmtInt } from "../utils/format";

const Row = ({ k, children }) => (
  <div className="flex justify-between gap-4 border-b border-white/10 py-2 text-sm last:border-0"><dt className="text-slate-400">{k}</dt><dd className="text-right font-medium text-slate-100">{children}</dd></div>
);
const Ok = ({ ok, yes = "Yes", no = "No" }) => (
  <span className={`inline-flex items-center gap-1 ${ok ? "text-emerald-400" : "text-red-400"}`}>{ok ? <CheckCircle2 size={15} /> : <XCircle size={15} />}{ok ? yes : no}</span>
);

export default function SystemInfo() {
  const { refreshKey } = useFilters();
  const info = useApi(() => api.systemInfo(), [refreshKey]);
  const health = useApi(() => api.health(), [refreshKey]);
  const i = info.data;
  return (
    <>
      <PageHeader title="System Information" description="Backend, database and model status, plus the known limitations of this prototype." />
      <DataState state={info} isEmpty={false}>
        {i && (
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <Card><CardHeader title="Application" /><dl className="px-5 py-2">
              <Row k="Name">{i.app.name}</Row><Row k="Version">{i.app.version}</Row>
              <Row k="API status"><Ok ok={health.data?.status === "ok"} yes="Online" no="Degraded" /></Row>
              <Row k="Python">{i.runtime.python}</Row><Row k="scikit-learn">{i.runtime.scikit_learn}</Row><Row k="Platform">{i.runtime.platform}</Row>
              <Row k="Max upload">{i.limits.max_upload_mb} MB</Row>
            </dl></Card>
            <Card><CardHeader title="Models" /><dl className="px-5 py-2">
              <Row k="Risk model (Random Forest)"><Ok ok={i.models.risk_model_present} yes="Present" no="Missing" /></Row>
              <Row k="Anomaly model (Isolation Forest)"><Ok ok={i.models.anomaly_model_present} yes="Present" no="Missing" /></Row>
              <Row k="Last trained">{fmtDateTime(i.models.trained_at)}</Row>
              <Row k="High threshold">{i.thresholds.alert_high_threshold}</Row><Row k="Moderate threshold">{i.thresholds.alert_moderate_threshold}</Row>
            </dl></Card>
            <Card><CardHeader title="Database" subtitle="Credentials are never shown" /><dl className="px-5 py-2">
              <Row k="Connected"><Ok ok={health.data?.database?.connected} yes="Connected" no="Not connected" /></Row>
              <Row k="Engine">{i.database.engine}</Row><Row k="URL"><span className="break-all text-xs">{i.database.url}</span></Row>
              {Object.entries(i.database.table_counts).map(([k, v]) => <Row key={k} k={k}>{fmtInt(v)}</Row>)}
            </dl></Card>
            <Card><CardHeader title="Limitations" /><ul className="list-disc space-y-2 px-8 py-4 text-sm text-slate-300">
              {i.limitations.map((l) => <li key={l}>{l}</li>)}
              <li>No external API is called: the system runs fully offline on the stored data. Real data is added through CSV upload.</li>
            </ul></Card>
          </div>
        )}
      </DataState>
    </>
  );
}
