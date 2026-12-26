'use client';

import { useQueryStates } from 'nuqs';

import { peopleSearchParams, type PeopleFilters } from './searchParams';

export function usePeopleFilters() {
  const [filters, setParams] = useQueryStates(peopleSearchParams);
  return {
    filters,
    setFilters: (patch: Partial<PeopleFilters>) => void setParams(patch, { history: 'replace' }),
    /** Keeps the list or the board, and the order. */
    clear: () => void setParams(({ view, sort }) => ({ ...EMPTY, view, sort }), { history: 'replace' }),
  };
}

const EMPTY = {
  search: null,
  job_id: null,
  stage: null,
  rule_result: null,
  source: null,
  candidate_type: null,
  candidate_source: null,
  on_hold: null,
  needs_action: null,
  include_withdrawn: null,
};
