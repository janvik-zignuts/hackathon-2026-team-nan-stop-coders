'use client';

import { useQueryStates } from 'nuqs';

import { candidateSearchParams, type CandidateFilters } from './searchParams';

export function useCandidateFilters() {
  const [filters, setParams] = useQueryStates(candidateSearchParams);
  return {
    filters,
    setFilters: (patch: Partial<CandidateFilters>) => setParams(patch, { history: 'replace' }),
    reset: () => setParams(null, { history: 'replace' }),
  };
}
