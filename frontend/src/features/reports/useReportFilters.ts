'use client';

import { useQueryStates } from 'nuqs';

import { reportListSearchParams, type ReportListFilters } from './searchParams';

export function useReportFilters() {
  const [filters, setParams] = useQueryStates(reportListSearchParams);
  return {
    filters,
    setFilters: (patch: Partial<ReportListFilters>) => void setParams(patch, { history: 'replace' }),
    clear: () => void setParams(null, { history: 'replace' }),
  };
}
