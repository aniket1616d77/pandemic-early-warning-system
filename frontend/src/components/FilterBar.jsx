import { FilterX } from "lucide-react";
import { useFilters } from "../hooks/useFilters";

/** Region / disease / date-range filters. `show` lets a page hide the ones it does not use. */
export default function FilterBar({ show = { region: true, disease: true, dates: true } }) {
  const { filters, setFilter, resetFilters, regions, diseases } = useFilters();
  const active = filters.regionId || filters.diseaseId || filters.start || filters.end || filters.q;
  return (
    <div className="card mb-5 flex flex-wrap items-end gap-3 p-3 !translate-y-0" aria-label="Filters">
      {show.region && (
        <div className="min-w-[180px] flex-1">
          <label className="label" htmlFor="f-region">Region</label>
          <select id="f-region" className="input" value={filters.regionId} onChange={(e) => setFilter({ regionId: e.target.value })}>
            <option value="">All regions</option>
            {regions.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
        </div>
      )}
      {show.disease && (
        <div className="min-w-[180px] flex-1">
          <label className="label" htmlFor="f-disease">Disease</label>
          <select id="f-disease" className="input" value={filters.diseaseId} onChange={(e) => setFilter({ diseaseId: e.target.value })}>
            <option value="">All diseases</option>
            {diseases.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        </div>
      )}
      {show.dates && (
        <>
          <div className="min-w-[140px]">
            <label className="label" htmlFor="f-start">From</label>
            <input id="f-start" type="date" className="input" value={filters.start} max={filters.end || undefined}
                   onChange={(e) => setFilter({ start: e.target.value })} />
          </div>
          <div className="min-w-[140px]">
            <label className="label" htmlFor="f-end">To</label>
            <input id="f-end" type="date" className="input" value={filters.end} min={filters.start || undefined}
                   onChange={(e) => setFilter({ end: e.target.value })} />
          </div>
        </>
      )}
      <button className="btn-ghost" onClick={resetFilters} disabled={!active} title="Clear all filters">
        <FilterX size={16} /> Clear
      </button>
    </div>
  );
}
