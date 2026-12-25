'use client';

import { useQueryStates } from 'nuqs';

import { jobSearchParams, type JobFilters } from './searchParams';

export function useJobFilters() {
  const [filters, setParams] = useQueryStates(jobSearchParams);
  return {
    filters,
    setFilters: (patch: Partial<JobFilters>) => setParams(patch, { history: 'replace' }),
    /** Shows every opening. Clearing the status would go back to the default, which is only the active ones. */
    showAll: () => setParams({ search: null, status: 'all' }),
  };
}
