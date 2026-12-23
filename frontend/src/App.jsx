import { Route, Routes } from "react-router-dom";
import AppLayout from "./layouts/AppLayout";
import Overview from "./pages/Overview";
import Surveillance from "./pages/Surveillance";
import RegionalRisk from "./pages/RegionalRisk";
import Predictions from "./pages/Predictions";
import Anomalies from "./pages/Anomalies";
import Trends from "./pages/Trends";
import Alerts from "./pages/Alerts";
import Datasets from "./pages/Datasets";
import ModelPerformance from "./pages/ModelPerformance";
import SystemInfo from "./pages/SystemInfo";
import { EmptyState } from "./components/ui";

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<Overview />} />
        <Route path="surveillance" element={<Surveillance />} />
        <Route path="regional-risk" element={<RegionalRisk />} />
        <Route path="predictions" element={<Predictions />} />
        <Route path="anomalies" element={<Anomalies />} />
        <Route path="trends" element={<Trends />} />
        <Route path="alerts" element={<Alerts />} />
        <Route path="datasets" element={<Datasets />} />
        <Route path="model" element={<ModelPerformance />} />
        <Route path="system" element={<SystemInfo />} />
        <Route path="*" element={<EmptyState title="Page not found" message="Use the sidebar to navigate." />} />
      </Route>
    </Routes>
  );
}
