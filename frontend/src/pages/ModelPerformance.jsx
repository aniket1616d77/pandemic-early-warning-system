import { Brain } from "lucide-react";
import { FeatureBars } from "../components/charts";
import { AnimatedNumber, Card, CardHeader, DataState, ErrorBanner, PageHeader, SuccessBanner } from "../components/ui";
import { useAction, useApi } from "../hooks/useApi";
import { useFilters } from "../hooks/useFilters";
import api from "../services/api";
import { fmtDate, fmtDateTime, fmtInt, fmtPct, fmtScore } from "../utils/format";

const fmt3 = (n) => fmtScore(n, 3);

function Metric({ label, value, format, sub }) {
  return (
    <div className="card p-4"><div className="text-xs font-medium text-slate-400">{label}</div>
      <div className="gradient-text mt-1 w-fit text-3xl font-bold tabular-nums"><AnimatedNumber value={value} format={format} integer={false} /></div>{sub && <div className="text-[11px] text-slate-400">{sub}</div>}</div>
  );
}

export default function ModelPerformance() {
  const { refresh, refreshKey } = useFilters();
  const res = useApi(() => api.modelMetrics(), [refreshKey]);
  const act = useAction();
  const m = res.data?.latest;
  const met = m?.metrics;

  const train = async () => {
    const r = await act.run(() => api.trainModel(), (x) => `Training finished. Accuracy ${fmtPct(x.training.metrics.accuracy)}, macro F1 ${fmtScore(x.training.metrics.f1_macro, 3)}.`);
    if (r) refresh();
  };
  const imp = m ? Object.entries(m.feature_importance).slice(0, 15).map(([feature, importance]) => ({ feature, importance })) : [];

  return (
    <>
      <PageHeader title="Model Performance"
        description="Random Forest outbreak-risk classifier evaluated on a chronological hold-out (the latest weeks), with a gap so no training label overlaps the test period."
        actions={<button className="btn-primary" onClick={train} disabled={act.busy}><Brain size={16} /> {act.busy ? "Training..." : "Re-train on database"}</button>} />
      <ErrorBanner message={act.error} /><SuccessBanner message={act.message} />
      <DataState state={res} isEmpty={res.data && !res.data.trained}
        emptyProps={{ title: "Model not trained yet", message: "Press Re-train on database (or run train_model.bat)." }}>
        {m && (
          <div className="space-y-5">
            <div className={`rounded-lg border p-3 text-sm ${m.synthetic_only ? "border-violet-400/30 bg-violet-500/10 text-violet-200" : "border-amber-400/30 bg-amber-500/10 text-amber-200"}`}>
              <b>Read with care: </b>{m.disclaimer}
            </div>
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
              <Metric label="Accuracy" value={met.accuracy} format={fmtPct} sub={`majority baseline ${fmtPct(met.baseline_majority_class_accuracy)}`} />
              <Metric label="Precision (macro)" value={met.precision_macro} format={fmt3} />
              <Metric label="Recall (macro)" value={met.recall_macro} format={fmt3} />
              <Metric label="F1 (macro)" value={met.f1_macro} format={fmt3} sub={`growth-rule baseline ${fmtScore(met.baseline_growth_rule_f1_macro, 3)}`} />
              <Metric label="Time-series CV F1" value={m.time_series_cv.f1_macro_mean} format={fmt3}
                sub={m.time_series_cv.f1_macro_std === null ? "" : `+/- ${fmtScore(m.time_series_cv.f1_macro_std, 3)} over ${m.time_series_cv.n_folds} folds`} />
            </div>
            <div className="grid grid-cols-1 gap-5 xl:grid-cols-2 [&>*]:min-w-0">
              <Card>
                <CardHeader title="Confusion matrix" subtitle="Rows = actual, columns = predicted (hold-out set)" />
                <div className="scroll-thin overflow-x-auto p-4">
                  <table className="w-full text-center text-sm">
                    <thead><tr><th className="th" /><th className="th text-center" colSpan={3}>Predicted</th></tr>
                      <tr><th className="th">Actual</th>{met.class_names.map((c) => <th key={c} className="th text-center">{c}</th>)}</tr></thead>
                    <tbody>{met.confusion_matrix.map((row, i) => {
                      const tot = row.reduce((a, b) => a + b, 0) || 1;
                      return (<tr key={i}><th className="th">{met.class_names[i]}</th>{row.map((v, j) => (
                        <td key={j} className="border border-navy-900 p-3 font-semibold tabular-nums" style={{ backgroundColor: `rgba(99,102,241,${0.08 + 0.8 * (v / tot)})`, color: v / tot > 0.5 ? "#fff" : "#e2e8f0" }}>{fmtInt(v)}</td>))}</tr>);
                    })}</tbody>
                  </table>
                  <table className="mt-4 w-full text-sm"><thead className="bg-white/5"><tr>{["Class", "Precision", "Recall", "F1", "Support"].map((h) => <th key={h} className="th">{h}</th>)}</tr></thead>
                    <tbody className="divide-y divide-white/5">{Object.entries(met.per_class).map(([k, v]) => (
                      <tr key={k}><td className="td font-medium">{k}</td><td className="td">{fmtScore(v.precision, 3)}</td><td className="td">{fmtScore(v.recall, 3)}</td><td className="td">{fmtScore(v.f1, 3)}</td><td className="td">{fmtInt(v.support)}</td></tr>))}</tbody></table>
                </div>
              </Card>
              <Card><CardHeader title="Feature importance" subtitle="Mean decrease in impurity (top 15)" /><div className="p-3"><FeatureBars data={imp} /></div></Card>
            </div>
            <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
              <Card className="card-pad text-sm text-slate-300">
                <h3 className="mb-2 font-semibold text-slate-100">How risk labels are defined</h3><p>{m.label_definition.text}</p>
                <p className="mt-2 text-xs text-slate-400">These are rule-derived labels from reported case counts, not clinical or epidemiological outbreak declarations.</p>
                <h3 className="mb-1 mt-4 font-semibold text-slate-100">Validation</h3>
                <p>Train: {fmtInt(m.n_train)} rows to {fmtDate(m.train_end_date)}. Test: {fmtInt(m.n_test)} rows, {fmtDate(m.test_start_date)} to {fmtDate(m.test_end_date)}. Trained {fmtDateTime(m.trained_at)}.</p>
                <p className="mt-2 text-xs text-slate-400">Uncertainty: the cross-validation spread above shows the score varies a lot between time windows, so a single test score should not be over-interpreted.</p>
              </Card>
              <Card>
                <CardHeader title="Training history" />
                <div className="scroll-thin overflow-x-auto"><table className="w-full text-sm"><thead className="bg-white/5"><tr>{["Trained", "Accuracy", "F1", "Data", ""].map((h) => <th key={h} className="th">{h}</th>)}</tr></thead>
                  <tbody className="divide-y divide-white/5">{res.data.history.map((h) => (
                    <tr key={h.id}><td className="td">{fmtDateTime(h.trained_at)}</td><td className="td">{fmtPct(h.accuracy)}</td><td className="td">{fmtScore(h.f1_macro, 3)}</td>
                      <td className="td text-xs">{h.synthetic_only ? "simulated" : "mixed/real"}</td><td className="td text-xs">{h.is_active ? "active" : ""}</td></tr>))}</tbody></table></div>
              </Card>
            </div>
          </div>
        )}
      </DataState>
    </>
  );
}
