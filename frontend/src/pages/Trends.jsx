import { useMemo } from "react";
import FilterBar from "../components/FilterBar";
import { CasesChart, EnvChart, MonthlyBars, RegionBars } from "../components/charts";
import { Card, CardHeader, DataState, PageHeader, ProvenanceBanner } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { useFilters } from "../hooks/useFilters";
import api from "../services/api";

// Mean cases by calendar month (1-12) -> simple seasonal pattern, derived from the stored monthly totals.
function seasonal(monthly, names) {
  const acc = {};
  monthly.forEach((row) => {
    const m = row.month.slice(5, 7);
    acc[m] = acc[m] || { month: m, n: 0 };
    acc[m].n += 1;
    names.forEach((d) => { acc[m][d] = (acc[m][d] || 0) + (row[d] || 0); });
  });
  const labels = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  return Object.values(acc).sort((a, b) => a.month.localeCompare(b.month)).map((r) => {
    const out = { month: labels[Number(r.month) - 1] };
    names.forEach((d) => { out[d] = Math.round((r[d] || 0) / r.n); });
    return out;
  });
}

export default function Trends() {
  const { params, refreshKey } = useFilters();
  const s = useApi(() => api.dashboard(params), [JSON.stringify(params), refreshKey]);
  const d = s.data;
  const seasonalData = useMemo(() => (d ? seasonal(d.disease_comparison_monthly, d.disease_names) : []), [d]);
  const empty = d && d.cases_over_time.length === 0;

  return (
    <>
      <PageHeader title="Historical Trends" description="Long-run case patterns, seasonality and environmental context from the stored records." />
      <FilterBar />
      <DataState state={s} isEmpty={empty} emptyProps={{ title: "No records in this selection", message: "Adjust the filters or load data." }}>
        {d && (
          <div className="space-y-5">
            <ProvenanceBanner simulated={d.simulated_data_in_use} disclaimer={d.disclaimer} />
            <Card><CardHeader title="Weekly cases by disease (stacked)" /><div className="p-3"><CasesChart data={d.cases_over_time} diseaseNames={d.disease_names} stacked height={320} /></div></Card>
            <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
              <Card><CardHeader title="Seasonal pattern" subtitle="Average monthly total by calendar month" /><div className="p-3"><MonthlyBars data={seasonalData} diseaseNames={d.disease_names} /></div></Card>
              <Card><CardHeader title="Monthly disease comparison" /><div className="p-3"><MonthlyBars data={d.disease_comparison_monthly} diseaseNames={d.disease_names} /></div></Card>
              <Card><CardHeader title="Environmental trends" /><div className="p-3"><EnvChart data={d.environment_trends} /></div></Card>
              <Card><CardHeader title="Cumulative cases by region" /><div className="p-3"><RegionBars data={d.cases_by_region} height={Math.max(260, d.cases_by_region.length * 34)} /></div></Card>
            </div>
          </div>
        )}
      </DataState>
    </>
  );
}
