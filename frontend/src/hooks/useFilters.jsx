import { createContext, useCallback, useContext, useMemo, useState } from "react";
import { useApi } from "./useApi";
import api from "../services/api";

const FilterContext = createContext(null);

/** Global filters (region / disease / dates / search) + a refresh counter shared by every page. */
export function FilterProvider({ children }) {
  const [filters, setFilters] = useState({ regionId: "", diseaseId: "", start: "", end: "", q: "" });
  const [refreshKey, setRefreshKey] = useState(0);

  const regions = useApi(() => api.regions(), [refreshKey]);
  const diseases = useApi(() => api.diseases(), [refreshKey]);
  const unread = useApi(() => api.alerts({ is_read: false, is_resolved: false, limit: 1 }), [refreshKey]);

  const setFilter = useCallback((patch) => setFilters((f) => ({ ...f, ...patch })), []);
  const resetFilters = useCallback(() => setFilters({ regionId: "", diseaseId: "", start: "", end: "", q: "" }), []);
  const refresh = useCallback(() => setRefreshKey((k) => k + 1), []);

  const value = useMemo(
    () => ({
      filters, setFilter, resetFilters, refresh, refreshKey,
      regions: regions.data?.items || [],
      diseases: diseases.data || [],
      unreadAlerts: unread.data?.total ?? 0,
      // API-ready params
      params: {
        region_id: filters.regionId, disease_id: filters.diseaseId,
        start: filters.start, end: filters.end,
      },
    }),
    [filters, setFilter, resetFilters, refresh, refreshKey, regions.data, diseases.data, unread.data],
  );
  return <FilterContext.Provider value={value}>{children}</FilterContext.Provider>;
}

export const useFilters = () => {
  const ctx = useContext(FilterContext);
  if (!ctx) throw new Error("useFilters must be used inside <FilterProvider>");
  return ctx;
};
