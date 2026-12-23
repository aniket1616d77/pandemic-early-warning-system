import { useEffect, useState } from "react";
import { Check, CheckCheck, Plus, Settings2, Trash2 } from "lucide-react";
import {
  Card, CardHeader, DataState, ErrorBanner, Field, KindBadge, Modal, PageHeader, Pagination, RiskBadge, SourceBadge, SuccessBanner,
} from "../components/ui";
import { useAction, useApi } from "../hooks/useApi";
import { useFilters } from "../hooks/useFilters";
import api from "../services/api";
import { fmtDate, fmtDateTime, fmtScore, riskStyle } from "../utils/format";

const PAGE = 15;

function NewAlert({ open, onClose, onSaved }) {
  const { regions, diseases } = useFilters();
  const blank = { region_id: "", disease_id: "", severity: "MODERATE", title: "", message: "" };
  const [f, setF] = useState(blank);
  const act = useAction();
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }));
  const submit = async (e) => {
    e.preventDefault();
    const res = await act.run(() => api.createAlert({
      region_id: Number(f.region_id), disease_id: f.disease_id ? Number(f.disease_id) : null,
      severity: f.severity, title: f.title, message: f.message }));
    if (res) { onSaved(); onClose(); setF(blank); }
  };
  return (
    <Modal open={open} onClose={onClose} title="Create manual alert">
      <form onSubmit={submit} className="space-y-4">
        <ErrorBanner message={act.error} />
        <div className="grid grid-cols-2 gap-3">
          <Field label="Region"><select required className="input" value={f.region_id} onChange={set("region_id")}><option value="">Select...</option>{regions.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}</select></Field>
          <Field label="Disease (optional)"><select className="input" value={f.disease_id} onChange={set("disease_id")}><option value="">-</option>{diseases.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select></Field>
        </div>
        <Field label="Severity"><select className="input" value={f.severity} onChange={set("severity")}><option>LOW</option><option>MODERATE</option><option>HIGH</option></select></Field>
        <Field label="Title"><input required minLength={3} maxLength={160} className="input" value={f.title} onChange={set("title")} /></Field>
        <Field label="Message"><textarea required minLength={3} rows={3} className="input" value={f.message} onChange={set("message")} /></Field>
        <div className="flex justify-end gap-2"><button type="button" className="btn-secondary" onClick={onClose}>Cancel</button><button className="btn-primary" disabled={act.busy}>Create alert</button></div>
      </form>
    </Modal>
  );
}

function Thresholds({ open, onClose, onSaved }) {
  const cur = useApi(() => api.settings(), [open], { enabled: open });
  const [v, setV] = useState({ high: "", mod: "" });
  const act = useAction();
  useEffect(() => { if (cur.data) setV({ high: cur.data.alert_high_threshold, mod: cur.data.alert_moderate_threshold }); }, [cur.data]);
  const save = async (e) => {
    e.preventDefault();
    const r = await act.run(() => api.updateSettings({ alert_high_threshold: Number(v.high), alert_moderate_threshold: Number(v.mod) }));
    if (r) { await act.run(() => api.runAnalysis({ generate_alerts: true })); onSaved(); onClose(); }
  };
  return (
    <Modal open={open} onClose={onClose} title="Alert thresholds">
      <form onSubmit={save} className="space-y-4">
        <ErrorBanner message={act.error || cur.error} />
        <p className="text-xs text-slate-400">Risk score = P(moderate) x 0.5 + P(high). Scores at or above a threshold produce that severity. Saving re-runs the analysis.</p>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Moderate from"><input type="number" step="0.01" min="0.01" max="1" required className="input" value={v.mod} onChange={(e) => setV({ ...v, mod: e.target.value })} /></Field>
          <Field label="High from"><input type="number" step="0.01" min="0.01" max="1" required className="input" value={v.high} onChange={(e) => setV({ ...v, high: e.target.value })} /></Field>
        </div>
        <div className="flex justify-end gap-2"><button type="button" className="btn-secondary" onClick={onClose}>Cancel</button><button className="btn-primary" disabled={act.busy}>{act.busy ? "Saving..." : "Save and re-run"}</button></div>
      </form>
    </Modal>
  );
}

export default function Alerts() {
  const { filters, params, refreshKey, refresh } = useFilters();
  const [sev, setSev] = useState("");
  const [status, setStatus] = useState("");
  const [offset, setOffset] = useState(0);
  useEffect(() => { setOffset(0); }, [filters]);
  const [newOpen, setNewOpen] = useState(false);
  const [thrOpen, setThrOpen] = useState(false);
  const act = useAction();

  const q = { region_id: params.region_id, disease_id: params.disease_id, severity: sev, q: filters.q,
    is_read: status === "unread" ? false : undefined, is_resolved: status === "resolved" ? true : status === "active" || status === "unread" ? false : undefined,
    limit: PAGE, offset };
  const list = useApi(() => api.alerts(q), [JSON.stringify(q), refreshKey]);
  const items = list.data?.items || [];

  const patch = async (id, body) => { const r = await act.run(() => api.updateAlert(id, body)); if (r) refresh(); };
  const del = async (id) => { if (window.confirm("Delete this alert?")) { const r = await act.run(() => api.deleteAlert(id), "Alert deleted."); if (r !== undefined) refresh(); } };
  const readAll = async () => { const r = await act.run(() => api.markAllRead(), (x) => `${x.updated} alert(s) marked as read.`); if (r) refresh(); };

  return (
    <>
      <PageHeader title="Alerts and Notifications"
        description="Alerts are generated automatically from the model risk score (configurable thresholds) and from Isolation Forest flags. They indicate statistical signals that merit monitoring."
        actions={<>
          <button className="btn-secondary" onClick={() => setThrOpen(true)}><Settings2 size={16} /> Thresholds</button>
          <button className="btn-secondary" onClick={readAll}><CheckCheck size={16} /> Mark all read</button>
          <button className="btn-primary" onClick={() => setNewOpen(true)}><Plus size={16} /> New alert</button></>} />
      <div className="card mb-5 flex flex-wrap gap-3 p-3">
        <select className="input !w-auto" value={sev} onChange={(e) => { setSev(e.target.value); setOffset(0); }} aria-label="Severity"><option value="">All severities</option><option>HIGH</option><option>MODERATE</option><option>LOW</option></select>
        <select className="input !w-auto" value={status} onChange={(e) => { setStatus(e.target.value); setOffset(0); }} aria-label="Status"><option value="">All statuses</option><option value="active">Active</option><option value="unread">Unread</option><option value="resolved">Resolved</option></select>
        <span className="self-center text-xs text-slate-400">Region/disease filters from the top bar also apply: pick them on another page.</span>
      </div>
      <ErrorBanner message={act.error} /><SuccessBanner message={act.message} />
      <Card>
        <CardHeader title="Alert history" subtitle={list.data ? `${list.data.total} alert(s)` : ""} />
        <DataState state={list} isEmpty={list.data && items.length === 0}
          emptyProps={{ title: "No alerts", message: "No alerts match, or no region currently exceeds the thresholds." }}>
          <ul className="divide-y divide-white/5">
            {items.map((a) => (
              <li key={a.id} className={`flex flex-wrap gap-3 px-4 py-3 sm:flex-nowrap sm:px-5 ${a.is_read ? "" : "bg-sky-500/10"}`}>
                <span className="mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full" style={{ backgroundColor: riskStyle(a.severity).hex }} />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <RiskBadge level={a.severity} small />
                    <span className="text-sm font-semibold text-slate-100">{a.title}</span>
                    {!a.is_read && <span className="rounded bg-sky-500/20 px-1.5 text-[10px] font-bold text-sky-300">UNREAD</span>}
                    {a.is_resolved && <span className="rounded bg-white/10 px-1.5 text-[10px] font-bold text-slate-300">RESOLVED</span>}
                    <KindBadge kind="MODEL_ESTIMATE" />
                  </div>
                  <p className="mt-1 text-sm text-slate-300">{a.message}</p>
                  <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-400">
                    <span>{a.region_name}</span><span>{a.disease_name}</span>
                    {a.as_of_date && <span>data week {fmtDate(a.as_of_date)}</span>}
                    {a.risk_score !== null && <span>score {fmtScore(a.risk_score)}</span>}
                    <span>created {fmtDateTime(a.created_at)}</span><span>{a.source === "AUTO" ? "auto-generated" : "manual"}</span>
                    <SourceBadge source={a.input_data_source} />
                  </div>
                </div>
                <div className="flex w-full shrink-0 items-start justify-end gap-1 sm:w-auto">
                  {!a.is_read && <button className="btn-ghost !p-1.5" title="Mark read" aria-label="Mark read" onClick={() => patch(a.id, { is_read: true })}><Check size={16} /></button>}
                  <button className="btn-ghost !px-2 !py-1 text-xs" onClick={() => patch(a.id, { is_resolved: !a.is_resolved, is_read: true })}>{a.is_resolved ? "Reopen" : "Resolve"}</button>
                  <button className="btn-ghost !p-1.5 text-red-400" aria-label="Delete alert" onClick={() => del(a.id)}><Trash2 size={15} /></button>
                </div>
              </li>
            ))}
          </ul>
          <Pagination total={list.data?.total || 0} limit={PAGE} offset={offset} onChange={setOffset} />
        </DataState>
      </Card>
      <NewAlert open={newOpen} onClose={() => setNewOpen(false)} onSaved={refresh} />
      <Thresholds open={thrOpen} onClose={() => setThrOpen(false)} onSaved={refresh} />
    </>
  );
}
