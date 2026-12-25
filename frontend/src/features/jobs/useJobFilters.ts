'use client';

import { useQueryStates } from 'nuqs';

import { jobSearchParams, type JobFilters } from './searchParams';

export function useJobFilters() {
  const [filters, setParams] = useQueryStates(jobSearchParams);
  return {
    filters,
    setFilters: (patch: Partial<JobFilters>) => setParams(patch, { history: 'replace' }),
    reset: () => setParams(null),
  };
}
