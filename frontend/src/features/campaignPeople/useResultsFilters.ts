'use client';

import { useQueryStates } from 'nuqs';

import { resultsSearchParams, type ResultsFilters } from './searchParams';

export function useResultsFilters() {
  const [filters, setParams] = useQueryStates(resultsSearchParams);
  return {
    filters,
    setFilters: (patch: Partial<ResultsFilters>) => void setParams(patch, { history: 'replace' }),
    clear: () => void setParams({ from: null, to: null, job_id: null }, { history: 'replace' }),
  };
}
