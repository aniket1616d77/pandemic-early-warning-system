import { Link } from "react-router-dom";
import { Activity, AlertTriangle, Database, Globe2, ShieldAlert, TriangleAlert } from "lucide-react";
import FilterBar from "../components/FilterBar";
import { DiseaseBurden, RegionRiskGrid } from "../components/insights";
import { AnomalyChart, CasesChart, EnvChart, MonthlyBars, RegionBars, RiskPie, RiskScoreBars } from "../components/charts";
import { Card, CardHeader, DataState, KpiCard, PageHeader, ProvenanceBanner, RiskBadge } from "../components/ui";
import { useApi } from "../hooks/useApi";
import { useFilters } from "../hooks/useFilters";
import api from "../services/api";
import { fmtDate, fmtInt } from "../utils/format";

export default function Overview() {
  const { params, refreshKey } = useFilters();
  const summary = useApi(() => api.dashboard(params), [JSON.stringify(params), refreshKey]);
  const alerts = useApi(() => api.alerts({ is_resolved: false, limit: 5 }), [refreshKey]);
  const d = summary.data;
  const k = d?.kpis;

  return (
    <>
      <PageHeader
        title="Pandemic Surveillance Dashboard"
        description="Surveillance snapshot built from the records stored in the database. Risk levels are model estimates."
      />
      <FilterBar />
      <DataState
        state={summary}
        isEmpty={d && d.kpis.total_records === 0}
        emptyProps={{
          title: "No surveillance records in the database",
          message: "Load the bundled simulated sample or upload a CSV on the Dataset Management page.",
          action: <Link className="btn-primary" to="/datasets">Go to Dataset Management</Link>,
        }}
      >
        {d && (
          <>
            <ProvenanceBanner simulated={d.simulated_data_in_use} disclaimer={d.disclaimer} />
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
              <KpiCard label="Total regions monitored" value={k.total_regions} icon={Globe2} tone="blue" />
              <KpiCard label="Total records analysed" value={k.total_records} icon={Database} tone="teal"
                       hint={d.data_range.start ? `${fmtDate(d.data_range.start)} - ${fmtDate(d.data_range.end)}` : undefined} />
              <KpiCard label="High-risk regions" value={k.high_risk_regions} icon={TriangleAlert} tone="red" />
              <KpiCard label="Moderate-risk regions" value={k.moderate_risk_regions} icon={Activity} tone="amber" />
              <KpiCard label="Detected anomalies" value={k.detected_anomalies} icon={ShieldAlert} tone="violet" />
              <KpiCard label="Active alerts" value={k.active_alerts} icon={AlertTriangle} tone="red"
                       hint={`${k.unread_alerts} unread`} />
            </div>

            <div className="mt-5 grid grid-cols-1 gap-5 xl:grid-cols-3">
              <Card className="xl:col-span-3">
                <CardHeader title="Disease surveillance analytics" subtitle="Reported cases by disease in the selected period (observations)" />
                <div className="p-4"><DiseaseBurden data={d.cases_over_time} diseaseNames={d.disease_names} /></div>
              </Card>
              <Card className="xl:col-span-2">
                <CardHeader title="Disease cases over time" subtitle="Weekly reported cases per disease (observations)" />
                <div className="p-3"><CasesChart data={d.cases_over_time} diseaseNames={d.disease_names} /></div>
              </Card>
              <Card>
                <CardHeader title="Risk category distribution" subtitle="Regions by their highest-risk disease (model estimate)" />
                <div className="p-3"><RiskPie data={d.risk_distribution_regions} /></div>
              </Card>
              <Card className="xl:col-span-2">
                <CardHeader title="Anomaly detection" subtitle="Isolation Forest scores (bars) against total cases" />
                <div className="p-3"><AnomalyChart data={d.anomaly_series} /></div>
              </Card>
              <Card>
                <CardHeader title="Regional risk scores" subtitle="Latest week, model estimate" />
                <div className="p-3"><RiskScoreBars data={d.regional_risk} height={Math.max(220, d.regional_risk.length * 34)} /></div>
              </Card>
              <Card className="xl:col-span-2">
                <CardHeader title="Environmental trends" subtitle="Temperature, humidity and rainfall (mean over selected regions)" />
                <div className="p-3"><EnvChart data={d.environment_trends} /></div>
              </Card>
              <Card>
                <CardHeader title="Cases by region" subtitle="Total reported cases in the selected period" />
                <div className="p-3"><RegionBars data={d.cases_by_region} height={Math.max(220, d.cases_by_region.length * 34)} /></div>
              </Card>
              <Card className="xl:col-span-3">
                <CardHeader title="Historical disease comparison" subtitle="Monthly totals per disease" />
                <div className="p-3"><MonthlyBars data={d.disease_comparison_monthly} diseaseNames={d.disease_names} /></div>
              </Card>
            </div>

            <Card className="mt-5">
              <CardHeader title="Regional risk overview" subtitle="Highest-risk disease per region, latest week (model estimate). Select a region for details."
                          actions={<Link to="/regional-risk" className="text-xs font-medium text-cyan-300 hover:text-cyan-200">Open assessment</Link>} />
              <RegionRiskGrid regions={d.regional_risk} />
            </Card>

            <Card className="mt-5">
              <CardHeader title="Latest active alerts" actions={<Link to="/alerts" className="text-xs font-medium text-cyan-300">View all</Link>} />
              <DataState state={alerts} isEmpty={alerts.data && alerts.data.items.length === 0}
                         emptyProps={{ title: "No active alerts", message: "No region currently exceeds the alert thresholds." }}>
                <ul className="divide-y divide-white/5">
                  {(alerts.data?.items || []).map((a) => (
                    <li key={a.id} className="flex flex-wrap items-center gap-3 px-5 py-3 text-sm">
                      <RiskBadge level={a.severity} small />
                      <span className="font-medium text-slate-100">{a.region_name}</span>
                      <span className="text-slate-400">{a.disease_name}</span>
                      <span className="ml-auto text-xs text-slate-400">week of {fmtDate(a.as_of_date)}</span>
                    </li>
                  ))}
                </ul>
              </DataState>
            </Card>
          </>
        )}
      </DataState>
    </>
  );
}
