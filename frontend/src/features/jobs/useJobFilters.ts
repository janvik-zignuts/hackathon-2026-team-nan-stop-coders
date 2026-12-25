'use client';

import { useQueryStates } from 'nuqs';

import type { JobFieldCode } from './types';
import { jobSearchParams } from './searchParams';

export function useJobFilters() {
  const [filters, setParams] = useQueryStates(jobSearchParams);
  return {
    filters,
    setField: (field: JobFieldCode | 'all') => setParams({ field }, { history: 'replace' }),
  };
}
