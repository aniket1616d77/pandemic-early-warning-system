import { useRef, useState } from "react";
import { FlaskConical, Trash2, Upload } from "lucide-react";
import {
  Card, CardHeader, DataState, ErrorBanner, PageHeader, SourceBadge, SuccessBanner, Spinner,
} from "../components/ui";
import { useAction, useApi } from "../hooks/useApi";
import { useFilters } from "../hooks/useFilters";
import api from "../services/api";
import { fmtDateTime, fmtInt } from "../utils/format";

function PreviewTable({ info }) {
  const cols = info.columns;
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
        {[["Rows", info.n_rows], ["Columns", info.n_columns], ["Duplicate rows", info.duplicate_rows], ["Invalid dates", info.invalid_dates]].map(([l, v]) => (
          <div key={l} className="rounded-lg bg-white/5 p-3"><div className="text-xs text-slate-400">{l}</div><div className="text-lg font-bold">{fmtInt(v)}</div></div>
        ))}
      </div>
      {info.missing_required_columns.length > 0 && <ErrorBanner message={`Missing required column(s): ${info.missing_required_columns.join(", ")}. Required: date, region, disease, reported_cases.`} />}
      {info.problems.filter((p) => !p.startsWith("Missing required")).map((p) => <div key={p} className="rounded-lg border border-amber-400/30 bg-amber-500/10 p-2.5 text-xs text-amber-200">{p}</div>)}
      <div className="text-xs text-slate-300"><b>Missing values per column: </b>
        {Object.keys(info.missing_values).length === 0 ? "none" : Object.entries(info.missing_values).map(([k, v]) => `${k}: ${v}`).join(", ")}</div>
      {info.unknown_columns.length > 0 && <div className="text-xs text-slate-400">Ignored extra columns: {info.unknown_columns.join(", ")}</div>}
      <div className="scroll-thin overflow-x-auto rounded-lg border border-white/10">
        <table className="w-full text-xs"><thead className="bg-white/5"><tr>{cols.map((c) => <th key={c} className="th">{c}</th>)}</tr></thead>
          <tbody className="divide-y divide-white/5">{info.preview.map((r, i) => <tr key={i}>{cols.map((c) => <td key={c} className="td whitespace-nowrap">{r[c] ?? <span className="text-slate-600">null</span>}</td>)}</tr>)}</tbody></table>
      </div>
    </div>
  );
}

export default function Datasets() {
  const { refresh, refreshKey } = useFilters();
  const list = useApi(() => api.datasets(), [refreshKey]);
  const fileRef = useRef(null);
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const prev = useAction();
  const up = useAction();
  const act = useAction();

  const choose = async (f) => {
    setFile(f || null); setPreview(null); up.reset();
    if (f) { const p = await prev.run(() => api.previewDataset(f)); if (p) setPreview(p); }
  };
  const upload = async () => {
    const r = await up.run(() => api.uploadDataset(file),
      (x) => `Saved ${fmtInt(x.ingest.rows_saved)} records (${x.ingest.rows_inserted} new, ${x.ingest.rows_updated} updated). ${x.analysis?.predictions_stored ?? 0} predictions refreshed.`);
    if (r) { setFile(null); setPreview(null); if (fileRef.current) fileRef.current.value = ""; refresh(); }
  };
  const loadSample = async () => {
    const r = await act.run(() => api.loadSample(), (x) => `Simulated sample loaded: ${fmtInt(x.dataset.n_rows_saved)} records.`);
    if (r) refresh();
  };
  const remove = async (id) => {
    if (!window.confirm("Delete this dataset and the records it contributed?")) return;
    const r = await act.run(() => api.deleteDataset(id), (x) => `Removed ${fmtInt(x.records_removed)} records. Re-run analysis to update predictions.`);
    if (r) refresh();
  };

  return (
    <>
      <PageHeader title="Dataset Management"
        description="Upload surveillance CSVs, check them before saving, and review dataset history. Required columns: date, region, disease, reported_cases. Optional: country, latitude, longitude, population, population_density, temperature_c, humidity_pct, rainfall_mm, data_source." />
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader title="Upload CSV" subtitle="Preview and validation run first; nothing is stored until you press Save." />
          <div className="space-y-4 p-4">
            <input ref={fileRef} type="file" accept=".csv,text/csv" className="input" onChange={(e) => choose(e.target.files?.[0])} aria-label="CSV file" />
            {prev.busy && <div className="flex items-center gap-2 text-sm text-slate-400"><Spinner /> Validating...</div>}
            <ErrorBanner message={prev.error || up.error} />
            <SuccessBanner message={up.message} />
            {preview && <PreviewTable info={preview} />}
            {preview && (
              <div className="flex justify-end">
                <button className="btn-primary" disabled={!preview.valid || up.busy} onClick={upload}><Upload size={16} /> {up.busy ? "Saving and analysing..." : "Save processed records"}</button>
              </div>
            )}
          </div>
        </Card>
        <Card className="card-pad">
          <h3 className="flex items-center gap-2 text-sm font-semibold"><FlaskConical size={16} className="text-violet-300" /> Simulated sample data</h3>
          <p className="mt-2 text-sm text-slate-300">A bundled <b>synthetic</b> data set (12 regions, 3 diseases, 156 weeks) for offline demonstration. It is simulated, not real surveillance data, and is labelled that way everywhere.</p>
          <button className="btn-secondary mt-3" onClick={loadSample} disabled={act.busy}>{act.busy ? "Loading..." : "Load / refresh sample"}</button>
          <div className="mt-3"><ErrorBanner message={act.error} /><SuccessBanner message={act.message} /></div>
        </Card>
      </div>

      <Card className="mt-5">
        <CardHeader title="Dataset history" />
        <DataState state={list} isEmpty={list.data && list.data.length === 0} emptyProps={{ title: "No datasets yet", message: "Upload a CSV or load the simulated sample." }}>
          <div className="scroll-thin overflow-x-auto">
            <table className="w-full min-w-[680px]">
              <thead className="bg-white/5"><tr>{["File", "Source", "Rows", "Columns", "Saved", "Status", "Uploaded", ""].map((h) => <th key={h} className="th">{h}</th>)}</tr></thead>
              <tbody className="divide-y divide-white/5">
                {(list.data || []).map((d) => (
                  <tr key={d.id} className="hover:bg-white/5">
                    <td className="td font-medium">{d.filename}</td><td className="td"><SourceBadge source={d.data_source} /></td>
                    <td className="td tabular-nums">{fmtInt(d.n_rows)}</td><td className="td">{d.n_columns}</td><td className="td tabular-nums">{fmtInt(d.n_rows_saved)}</td>
                    <td className="td">{d.status}</td><td className="td text-xs">{fmtDateTime(d.uploaded_at)}</td>
                    <td className="td text-right"><button className="btn-ghost !p-1.5 text-red-400" aria-label="Delete dataset" onClick={() => remove(d.id)}><Trash2 size={15} /></button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </DataState>
      </Card>
    </>
  );
}
