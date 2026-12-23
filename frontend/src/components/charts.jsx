import { useId } from "react";
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ComposedChart, Legend, Line, LineChart, Pie, PieChart,
  ResponsiveContainer, Scatter, Tooltip, XAxis, YAxis,
} from "recharts";
import { useMediaQuery, useReducedMotion } from "../hooks/useMotion";
import { fmtDate, fmtInt, RISK_STYLES, shortDate } from "../utils/format";

// Series colours stay in the blue / cyan / violet family: red, amber and green are reserved for risk.
export const PALETTE = ["#38bdf8", "#a78bfa", "#f472b6", "#60a5fa", "#22d3ee", "#c084fc"];
const AXIS = { fontSize: 11, fill: "#94a3b8" };
const GRID = "rgba(148,163,184,0.14)";
const ANOMALY = "#f87171";
const LINE_CURSOR = { stroke: "#818cf8", strokeDasharray: "4 4" };
const BAR_CURSOR = { fill: "rgba(129,140,248,0.10)" };

const useAnim = () => ({ isAnimationActive: !useReducedMotion(), animationDuration: 900, animationEasing: "ease-out" });
const useCategoryWidth = () => (useMediaQuery("(max-width: 639px)") ? 96 : 140);

function Box({ height = 280, children }) {
  return (
    <div style={{ width: "100%", height }}>
      <ResponsiveContainer>{children}</ResponsiveContainer>
    </div>
  );
}

function ChartTooltip({ active, payload, label, format = fmtInt, labelFormat }) {
  const rows = (payload || []).filter((p) => p.value !== null && p.value !== undefined && p.dataKey !== "date");
  if (!active || !rows.length) return null;
  return (
    <div className="min-w-[160px] rounded-xl border border-white/15 bg-navy-900/95 px-3 py-2 text-xs shadow-2xl backdrop-blur">
      {label !== undefined && label !== "" && <div className="mb-1 font-semibold text-white">{labelFormat ? labelFormat(label) : label}</div>}
      {rows.map((p) => (
        <div key={`${p.name}-${p.dataKey}`} className="flex items-center gap-2 py-0.5">
          <span className="h-2 w-2 rounded-full" style={{ backgroundColor: p.payload?.fill || p.color || p.fill }} />
          <span className="text-slate-300">{p.name}</span>
          <span className="ml-auto pl-3 font-semibold tabular-nums text-white">{format(p.value, p.name)}</span>
        </div>
      ))}
    </div>
  );
}

const legend = <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 12 }} formatter={(v) => <span style={{ color: "#cbd5e1" }}>{v}</span>} />;

/** Vertical fade used under area series and on bars. */
function Gradient({ id, color, from = 0.55, to = 0.03, horizontal = false }) {
  return (
    <linearGradient id={id} x1="0" y1="0" x2={horizontal ? "1" : "0"} y2={horizontal ? "0" : "1"}>
      <stop offset="0%" stopColor={color} stopOpacity={from} />
      <stop offset="100%" stopColor={color} stopOpacity={to} />
    </linearGradient>
  );
}

export function CasesChart({ data, diseaseNames = [], stacked = false, height = 300 }) {
  const id = useId();
  const anim = useAnim();
  return (
    <Box height={height}>
      <AreaChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
        <defs>
          {diseaseNames.map((name, i) => (
            <Gradient key={name} id={`${id}-${i}`} color={PALETTE[i % PALETTE.length]} from={stacked ? 0.75 : 0.45} to={stacked ? 0.2 : 0.02} />
          ))}
        </defs>
        <CartesianGrid stroke={GRID} strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="date" tick={AXIS} tickLine={false} axisLine={false} tickFormatter={shortDate} interval="preserveStartEnd" minTickGap={24} />
        <YAxis tick={AXIS} tickLine={false} axisLine={false} tickFormatter={fmtInt} width={52} />
        <Tooltip content={<ChartTooltip labelFormat={fmtDate} />} cursor={LINE_CURSOR} />
        {legend}
        {diseaseNames.map((name, i) => (
          <Area
            key={name} type="monotone" dataKey={name} name={name}
            stackId={stacked ? "1" : undefined} stroke={PALETTE[i % PALETTE.length]}
            fill={`url(#${id}-${i})`} fillOpacity={1} strokeWidth={2} dot={false} {...anim}
          />
        ))}
      </AreaChart>
    </Box>
  );
}

export function TrendLine({ data, height = 220, anomalyDates = [] }) {
  const anim = useAnim();
  const flagged = new Set((anomalyDates || []).map(String));
  const withFlag = data.map((d) => ({ ...d, flagged: flagged.has(String(d.date)) ? d.cases : null }));
  return (
    <Box height={height}>
      <ComposedChart data={withFlag} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
        <CartesianGrid stroke={GRID} strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="date" tick={AXIS} tickLine={false} axisLine={false} tickFormatter={shortDate} interval="preserveStartEnd" minTickGap={24} />
        <YAxis tick={AXIS} tickLine={false} axisLine={false} tickFormatter={fmtInt} width={48} />
        <Tooltip content={<ChartTooltip labelFormat={fmtDate} />} cursor={LINE_CURSOR} />
        <Line type="monotone" dataKey="cases" name="Reported cases" stroke="#38bdf8" strokeWidth={2.5} dot={false} {...anim} />
        <Scatter dataKey="flagged" name="Anomaly flagged" fill={ANOMALY} {...anim} />
      </ComposedChart>
    </Box>
  );
}

/** Donut with the total in the middle and a share breakdown underneath. */
export function RiskPie({ data, height = 220, unit = "regions" }) {
  const anim = useAnim();
  const total = data.reduce((s, d) => s + d.value, 0);
  if (!total) return <div className="flex items-center justify-center text-sm text-slate-400" style={{ height }}>No estimates in this selection</div>;
  const colour = (name) => (RISK_STYLES[name] || RISK_STYLES.LOW).hex;
  const share = (v) => Math.round((v / total) * 100);
  return (
    <div>
      <div className="relative">
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-3xl font-bold tabular-nums text-white">{fmtInt(total)}</span>
          <span className="text-[11px] uppercase tracking-wider text-slate-400">{unit}</span>
        </div>
        <Box height={height}>
          <PieChart>
            <Pie data={data.filter((d) => d.value > 0)} dataKey="value" nameKey="name" innerRadius="68%" outerRadius="92%"
                 paddingAngle={3} cornerRadius={6} stroke="none" {...anim}>
              {data.filter((d) => d.value > 0).map((d) => <Cell key={d.name} fill={colour(d.name)} />)}
            </Pie>
            <Tooltip content={<ChartTooltip format={(v) => `${v} of ${total}`} />} wrapperStyle={{ zIndex: 20 }} />
          </PieChart>
        </Box>
      </div>
      <ul className="mt-3 space-y-2.5 px-2 pb-1">
        {data.map((d) => (
          <li key={d.name} className="text-xs">
            <div className="mb-1 flex justify-between">
              <span className={`font-semibold ${(RISK_STYLES[d.name] || RISK_STYLES.LOW).text}`}>{d.name}</span>
              <span className="tabular-nums text-slate-300">{d.value} ({share(d.value)}%)</span>
            </div>
            <div className="h-1.5 overflow-hidden rounded-full bg-white/10">
              <div className="h-full origin-left animate-grow rounded-full" style={{ width: `${share(d.value)}%`, backgroundColor: colour(d.name) }} />
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function RegionBars({ data, height = 300, dataKey = "cases", nameKey = "region", color = "#3b82f6" }) {
  const id = useId();
  const anim = useAnim();
  const width = useCategoryWidth();
  return (
    <Box height={height}>
      <BarChart data={data} layout="vertical" margin={{ top: 4, right: 16, left: 0, bottom: 0 }}>
        <defs><Gradient id={id} color={color} from={0.45} to={1} horizontal /></defs>
        <CartesianGrid stroke={GRID} strokeDasharray="3 3" horizontal={false} />
        <XAxis type="number" tick={AXIS} tickLine={false} axisLine={false} tickFormatter={fmtInt} />
        <YAxis type="category" dataKey={nameKey} tick={AXIS} tickLine={false} axisLine={false} width={width} interval={0} />
        <Tooltip content={<ChartTooltip />} cursor={BAR_CURSOR} />
        <Bar dataKey={dataKey} name="Reported cases" fill={`url(#${id})`} radius={[0, 6, 6, 0]} {...anim} />
      </BarChart>
    </Box>
  );
}

export function RiskScoreBars({ data, height = 300 }) {
  const anim = useAnim();
  const width = useCategoryWidth();
  const rows = data.map((d) => ({ ...d, fill: (RISK_STYLES[d.risk_level] || RISK_STYLES.LOW).hex }));
  return (
    <Box height={height}>
      <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 16, left: 0, bottom: 0 }}>
        <CartesianGrid stroke={GRID} strokeDasharray="3 3" horizontal={false} />
        <XAxis type="number" domain={[0, 1]} tick={AXIS} tickLine={false} axisLine={false} />
        <YAxis type="category" dataKey="region_name" tick={AXIS} tickLine={false} axisLine={false} width={width} interval={0} />
        <Tooltip content={<ChartTooltip format={(v) => Number(v).toFixed(2)} />} cursor={BAR_CURSOR} />
        <Bar dataKey="risk_score" name="Risk score" radius={[0, 6, 6, 0]} {...anim}>
          {rows.map((d) => <Cell key={d.region_id} fill={d.fill} />)}
        </Bar>
      </BarChart>
    </Box>
  );
}

export function AnomalyChart({ data, height = 300 }) {
  const anim = useAnim();
  return (
    <Box height={height}>
      <ComposedChart data={data} margin={{ top: 8, right: 4, left: 0, bottom: 0 }}>
        <CartesianGrid stroke={GRID} strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="date" tick={AXIS} tickLine={false} axisLine={false} tickFormatter={shortDate} interval="preserveStartEnd" minTickGap={24} />
        <YAxis yAxisId="cases" tick={AXIS} tickLine={false} axisLine={false} tickFormatter={fmtInt} width={52} />
        <YAxis yAxisId="score" orientation="right" domain={[0, 1]} tick={AXIS} tickLine={false} axisLine={false} width={30} />
        <Tooltip content={<ChartTooltip labelFormat={fmtDate} format={(v, n) => (n === "Anomaly score" ? Number(v).toFixed(2) : fmtInt(v))} />}
                 cursor={LINE_CURSOR} />
        {legend}
        <Bar yAxisId="score" dataKey="anomaly_score" name="Anomaly score" fill="#a78bfa" fillOpacity={0.6} barSize={6} radius={[3, 3, 0, 0]} {...anim} />
        <Line yAxisId="cases" type="monotone" dataKey="cases" name="Total reported cases" stroke="#22d3ee" strokeWidth={2.5} dot={false} {...anim} />
        <Scatter yAxisId="cases" dataKey="cases_flagged" name="Week with flagged anomaly" fill={ANOMALY} {...anim} />
      </ComposedChart>
    </Box>
  );
}

export function EnvChart({ data, height = 280 }) {
  const anim = useAnim();
  return (
    <Box height={height}>
      <LineChart data={data} margin={{ top: 8, right: 4, left: 0, bottom: 0 }}>
        <CartesianGrid stroke={GRID} strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="date" tick={AXIS} tickLine={false} axisLine={false} tickFormatter={shortDate} interval="preserveStartEnd" minTickGap={24} />
        <YAxis yAxisId="a" tick={AXIS} tickLine={false} axisLine={false} width={34} />
        <YAxis yAxisId="b" orientation="right" tick={AXIS} tickLine={false} axisLine={false} width={38} />
        <Tooltip content={<ChartTooltip labelFormat={fmtDate} format={(v) => v} />} cursor={LINE_CURSOR} />
        {legend}
        <Line yAxisId="a" type="monotone" dataKey="temperature_c" name="Temperature (C)" stroke="#f472b6" strokeWidth={2} dot={false} {...anim} />
        <Line yAxisId="a" type="monotone" dataKey="humidity_pct" name="Humidity (%)" stroke="#a78bfa" strokeWidth={2} dot={false} {...anim} />
        <Line yAxisId="b" type="monotone" dataKey="rainfall_mm" name="Rainfall (mm)" stroke="#22d3ee" strokeWidth={1.5} dot={false} {...anim} />
      </LineChart>
    </Box>
  );
}

export function MonthlyBars({ data, diseaseNames = [], height = 300 }) {
  const anim = useAnim();
  return (
    <Box height={height}>
      <BarChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
        <CartesianGrid stroke={GRID} strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="month" tick={AXIS} tickLine={false} axisLine={false} interval="preserveStartEnd" minTickGap={16} />
        <YAxis tick={AXIS} tickLine={false} axisLine={false} tickFormatter={fmtInt} width={52} />
        <Tooltip content={<ChartTooltip />} cursor={BAR_CURSOR} />
        {legend}
        {diseaseNames.map((n, i) => <Bar key={n} dataKey={n} name={n} fill={PALETTE[i % PALETTE.length]} radius={[3, 3, 0, 0]} {...anim} />)}
      </BarChart>
    </Box>
  );
}

export function FeatureBars({ data, height = 340 }) {
  const id = useId();
  const anim = useAnim();
  const width = useCategoryWidth();
  return (
    <Box height={height}>
      <BarChart data={data} layout="vertical" margin={{ top: 4, right: 16, left: 0, bottom: 0 }}>
        <defs><Gradient id={id} color="#8b5cf6" from={0.45} to={1} horizontal /></defs>
        <CartesianGrid stroke={GRID} strokeDasharray="3 3" horizontal={false} />
        <XAxis type="number" tick={AXIS} tickLine={false} axisLine={false} />
        <YAxis type="category" dataKey="feature" tick={AXIS} tickLine={false} axisLine={false} width={width} interval={0} />
        <Tooltip content={<ChartTooltip format={(v) => Number(v).toFixed(3)} />} cursor={BAR_CURSOR} />
        <Bar dataKey="importance" name="Importance" fill={`url(#${id})`} radius={[0, 6, 6, 0]} {...anim} />
      </BarChart>
    </Box>
  );
}
