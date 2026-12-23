import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  Activity, AlertTriangle, BarChart3, Bell, BrainCircuit, ChevronsLeft, ChevronsRight, Database, Gauge, Info, LineChart, Map,
  Menu, RefreshCw, Search, ShieldAlert, X,
} from "lucide-react";
import { useFilters } from "../hooks/useFilters";

const NAV = [
  { to: "/", label: "Overview", icon: Gauge, end: true },
  { to: "/surveillance", label: "Disease Surveillance", icon: Activity },
  { to: "/regional-risk", label: "Regional Risk", icon: Map },
  { to: "/predictions", label: "AI Predictions", icon: BrainCircuit },
  { to: "/anomalies", label: "Anomaly Detection", icon: ShieldAlert },
  { to: "/trends", label: "Historical Trends", icon: LineChart },
  { to: "/alerts", label: "Alerts", icon: AlertTriangle },
  { to: "/datasets", label: "Dataset Management", icon: Database },
  { to: "/model", label: "Model Performance", icon: BarChart3 },
  { to: "/system", label: "System Information", icon: Info },
];

const STORAGE_KEY = "pews.sidebar.collapsed";
const readCollapsed = () => {
  try { return localStorage.getItem(STORAGE_KEY) === "1"; } catch { return false; }
};

function Sidebar({ collapsed = false, onNavigate, onToggle }) {
  const { unreadAlerts } = useFilters();
  return (
    <div className="flex h-full flex-col border-r border-white/10 bg-navy-900/80 text-slate-200 backdrop-blur-xl">
      <div className={`flex items-center gap-3 py-5 ${collapsed ? "justify-center px-2" : "px-5"}`}>
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-400 via-blue-600 to-violet-600 text-white shadow-lg shadow-indigo-700/50">
          <Activity size={20} />
        </div>
        {!collapsed && (
          <div className="leading-tight">
            <div className="gradient-text text-base font-bold tracking-wide">PEWS</div>
            <div className="whitespace-nowrap text-[11px] text-slate-400">Pandemic Early Warning</div>
          </div>
        )}
      </div>
      <nav className="scroll-thin flex-1 space-y-1 overflow-y-auto overflow-x-hidden px-3 pb-4" aria-label="Main navigation">
        {NAV.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to} to={to} end={end} onClick={onNavigate}
            title={collapsed ? label : undefined} aria-label={collapsed ? label : undefined}
            className={({ isActive }) =>
              `group relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition duration-200 ${collapsed ? "justify-center" : ""} ${
                isActive
                  ? "bg-gradient-to-r from-blue-600/35 via-indigo-600/25 to-violet-600/10 text-white ring-1 ring-inset ring-indigo-400/30"
                  : "text-slate-400 hover:bg-white/5 hover:text-white"
              }`
            }
          >
            {({ isActive }) => (
              <>
                {isActive && <span className="absolute inset-y-2 left-0 w-1 rounded-r-full bg-gradient-to-b from-cyan-300 to-violet-400 shadow-[0_0_10px_#22d3ee]" />}
                <Icon size={18} className={`shrink-0 transition-transform duration-200 group-hover:scale-110 ${isActive ? "text-cyan-300" : ""}`} />
                {!collapsed && <span className="flex-1 whitespace-nowrap">{label}</span>}
                {to === "/alerts" && unreadAlerts > 0 && (
                  <span className={`rounded-full bg-red-500 font-bold text-white ${collapsed ? "absolute right-2 top-1.5 h-2 w-2" : "px-1.5 py-0.5 text-[10px]"}`}>
                    {collapsed ? "" : unreadAlerts}
                  </span>
                )}
              </>
            )}
          </NavLink>
        ))}
      </nav>
      {onToggle && (
        <button
          type="button" onClick={onToggle} aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"} aria-expanded={!collapsed}
          className="mx-3 mb-2 flex items-center justify-center gap-2 rounded-xl py-2 text-xs font-medium text-slate-400 transition hover:bg-white/5 hover:text-white"
        >
          {collapsed ? <ChevronsRight size={18} /> : <><ChevronsLeft size={18} /> Collapse</>}
        </button>
      )}
      {!collapsed && (
        <div className="border-t border-white/10 px-5 py-4 text-[11px] leading-relaxed text-slate-400">
          Research decision-support prototype. Not a diagnostic tool.
          <div className="mt-1 text-slate-500">SDG 3 - Good Health and Well-being</div>
        </div>
      )}
    </div>
  );
}

export default function AppLayout() {
  const [open, setOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const { filters, setFilter, refresh, unreadAlerts } = useFilters();
  const [spinning, setSpinning] = useState(false);
  const navigate = useNavigate();
  const { pathname } = useLocation();

  useEffect(() => {
    try { localStorage.setItem(STORAGE_KEY, collapsed ? "1" : "0"); } catch { /* storage unavailable */ }
  }, [collapsed]);

  useEffect(() => {
    document.getElementById("main-scroll")?.scrollTo(0, 0);
    setOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  const doRefresh = () => {
    setSpinning(true);
    refresh();
    setTimeout(() => setSpinning(false), 700);
  };

  return (
    <div className="relative flex h-screen h-[100dvh] overflow-hidden">
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
        <div className="absolute -left-40 -top-40 h-[34rem] w-[34rem] animate-drift rounded-full bg-blue-600/20 blur-[120px]" />
        <div className="absolute -right-40 top-1/4 h-[30rem] w-[30rem] animate-drift rounded-full bg-violet-600/20 blur-[120px] [animation-delay:-6s]" />
        <div className="absolute -bottom-48 left-1/3 h-[28rem] w-[28rem] animate-drift rounded-full bg-cyan-500/10 blur-[120px] [animation-delay:-12s]" />
      </div>

      <aside className={`relative z-20 hidden shrink-0 transition-[width] duration-300 ease-out lg:block ${collapsed ? "w-[76px]" : "w-64"}`}>
        <Sidebar collapsed={collapsed} onToggle={() => setCollapsed((c) => !c)} />
      </aside>

      {open && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 animate-fade-in bg-navy-950/70 backdrop-blur-sm" onClick={() => setOpen(false)} />
          <div className="absolute inset-y-0 left-0 w-64 animate-slide-in shadow-2xl">
            <button className="absolute right-2 top-2 z-10 rounded-lg p-1 text-slate-300 hover:bg-white/10" onClick={() => setOpen(false)} aria-label="Close menu">
              <X size={18} />
            </button>
            <Sidebar onNavigate={() => setOpen(false)} />
          </div>
        </div>
      )}

      <div className="relative flex min-w-0 flex-1 flex-col">
        <header className="z-20 flex items-center gap-2 border-b border-white/10 bg-navy-900/60 px-3 py-3 backdrop-blur-xl sm:gap-3 sm:px-6">
          <button className="btn-ghost !p-2 lg:hidden" onClick={() => setOpen(true)} aria-label="Open menu">
            <Menu size={20} />
          </button>
          <div className="relative min-w-0 max-w-md flex-1">
            <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              className="input !pl-9" type="search" placeholder="Search regions, diseases, alerts..."
              value={filters.q} onChange={(e) => setFilter({ q: e.target.value })} aria-label="Search"
            />
          </div>
          <div className="ml-auto flex items-center gap-2">
            <button className="btn-secondary" onClick={doRefresh} title="Reload data and refresh every page" aria-label="Refresh">
              <RefreshCw size={16} className={spinning ? "animate-spin" : ""} />
              <span className="hidden sm:inline">Refresh</span>
            </button>
            <button className="btn-ghost relative !p-2" onClick={() => navigate("/alerts")} aria-label={`${unreadAlerts} unread alerts`}>
              <Bell size={20} />
              {unreadAlerts > 0 && (
                <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-red-500 px-1 text-[10px] font-bold text-white">
                  {unreadAlerts}
                </span>
              )}
            </button>
          </div>
        </header>
        <main id="main-scroll" className="scroll-thin flex-1 overflow-y-auto overflow-x-hidden px-3 py-5 sm:px-6">
          <div key={pathname} className="mx-auto max-w-7xl animate-page-in"><Outlet /></div>
        </main>
      </div>
    </div>
  );
}
