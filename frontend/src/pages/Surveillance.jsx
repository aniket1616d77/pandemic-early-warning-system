import { useEffect, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import FilterBar from "../components/FilterBar";
import { CasesChart, RegionBars } from "../components/charts";
import {
  Card, CardHeader, DataState, ErrorBanner, Field, Modal, PageHeader, Pagination, SourceBadge, SuccessBanner,
} from "../components/ui";
import { useAction, useApi } from "../hooks/useApi";
import { useFilters } from "../hooks/useFilters";
import api from "../services/api";
import { fmtDate, fmtInt } from "../utils/format";

const PAGE = 25;

function AddRecordModal({ open, onClose, onSaved }) {
  const { regions, diseases } = useFilters();
  const [form, setForm] = useState({ region_id: "", disease_id: "", record_date: "", reported_cases: "" });
  const act = useAction();
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));
  const submit = async (e) => {
    e.preventDefault();
    const res = await act.run(() =>
      api.createRecord({
        region_id: Number(form.region_id), disease_id: Number(form.disease_id),
        record_date: form.record_date, reported_cases: Number(form.reported_cases),
      }),
    );
    if (res) { onSaved(); onClose(); setForm({ region_id: "", disease_id: "", record_date: "", reported_cases: "" }); }
  };
  return (
    <Modal open={open} onClose={onClose} title="Add disease record">
      <form onSubmit={submit} className="space-y-4">
        <ErrorBanner message={act.error} />
        <Field label="Region">
          <select required className="input" value={form.region_id} onChange={set("region_id")}>
            <option value="">Select...</option>
            {regions.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
        </Field>
        <Field label="Disease">
          <select required className="input" value={form.disease_id} onChange={set("disease_id")}>
            <option value="">Select...</option>
            {diseases.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Week date"><input required type="date" className="input" value={form.record_date} onChange={set("record_date")} /></Field>
          <Field label="Reported cases"><input required type="number" min="0" className="input" value={form.reported_cases} onChange={set("reported_cases")} /></Field>
        </div>
        <p className="text-xs text-slate-400">Saved as a manual entry. Use Refresh on the Predictions page to re-run the analysis.</p>
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn-primary" disabled={act.busy}>{act.busy ? "Saving..." : "Save record"}</button>
        </div>
      </form>
    </Modal>
  );
}

export default function Surveillance() {
  const { filters, params, refreshKey, refresh } = useFilters();
  const [offset, setOffset] = useState(0);
  useEffect(() => { setOffset(0); }, [filters]);
  const [open, setOpen] = useState(false);
  const act = useAction();
  const key = [JSON.stringify(params), filters.q, offset, refreshKey];
  const records = useApi(() => api.records({ ...params, q: filters.q, limit: PAGE, offset }), key);
  const summary = useApi(() => api.dashboard(params), [JSON.stringify(params), refreshKey]);
  const items = records.data?.items || [];

  const remove = async (id) => {
    if (!window.confirm("Delete this record?")) return;
    const res = await act.run(() => api.deleteRecord(id), "Record deleted.");
    if (res !== undefined) { refresh(); }
  };

  return (
    <>
      <PageHeader
        title="Disease Surveillance"
        description="Reported case counts stored in the database. Use the filters or the search box to narrow the table."
        actions={<button className="btn-primary" onClick={() => setOpen(true)}><Plus size={16} /> Add record</button>}
      />
      <FilterBar />
      <ErrorBanner message={act.error} />
      <SuccessBanner message={act.message} />
      <div className="mt-2 grid grid-cols-1 gap-5 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader title="Cases over time" />
          <DataState state={summary} isEmpty={summary.data && summary.data.cases_over_time.length === 0}
                     emptyProps={{ title: "No cases in this selection" }}>
            <div className="p-3"><CasesChart data={summary.data?.cases_over_time || []} diseaseNames={summary.data?.disease_names || []} /></div>
          </DataState>
        </Card>
        <Card>
          <CardHeader title="Cases by region" />
          <DataState state={summary} isEmpty={summary.data && summary.data.cases_by_region.length === 0} emptyProps={{ title: "No data" }}>
            <div className="p-3"><RegionBars data={summary.data?.cases_by_region || []} height={300} /></div>
          </DataState>
        </Card>
      </div>

      <Card className="mt-5">
        <CardHeader title="Disease records" subtitle={records.data ? `${fmtInt(records.data.total)} matching records` : ""} />
        <DataState state={records} isEmpty={records.data && items.length === 0}
                   emptyProps={{ title: "No records match", message: "Try clearing the filters or search." }}>
          <div className="scroll-thin overflow-x-auto">
            <table className="w-full min-w-[640px]">
              <thead className="bg-white/5"><tr>
                {["Week", "Region", "Disease", "Reported cases", "Source", ""].map((h) => <th key={h} className="th">{h}</th>)}
              </tr></thead>
              <tbody className="divide-y divide-white/5">
                {items.map((r) => (
                  <tr key={r.id} className="hover:bg-white/5">
                    <td className="td">{fmtDate(r.record_date)}</td>
                    <td className="td font-medium">{r.region_name}</td>
                    <td className="td">{r.disease_name}</td>
                    <td className="td tabular-nums">{fmtInt(r.reported_cases)}</td>
                    <td className="td"><SourceBadge source={r.data_source} /></td>
                    <td className="td text-right">
                      <button className="btn-ghost !p-1.5 text-red-400" onClick={() => remove(r.id)} aria-label="Delete record"><Trash2 size={15} /></button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination total={records.data?.total || 0} limit={PAGE} offset={offset} onChange={setOffset} />
        </DataState>
      </Card>
      <AddRecordModal open={open} onClose={() => setOpen(false)} onSaved={refresh} />
    </>
  );
}
