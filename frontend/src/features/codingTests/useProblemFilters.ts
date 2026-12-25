'use client';

import { useQueryStates } from 'nuqs';

import { problemSearchParams, type ProblemFilters } from './searchParams';

export function useProblemFilters() {
  const [filters, setParams] = useQueryStates(problemSearchParams);
  return {
    filters,
    setFilters: (patch: Partial<ProblemFilters>) => setParams(patch, { history: 'replace' }),
    reset: () => setParams(null),
  };
}
