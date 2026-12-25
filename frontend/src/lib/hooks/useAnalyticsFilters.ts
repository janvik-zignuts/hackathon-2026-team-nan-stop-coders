'use client';

import { useQueryStates } from 'nuqs';

import { analyticsSearchParams, changeFilters, type AnalyticsFilters } from '@/lib/analyticsFilters';

/** The job and the days of the numbers on a page, kept in its address. */
export function useAnalyticsFilters() {
  const [values, setValues] = useQueryStates(analyticsSearchParams);
  // An address typed by hand can have its days the wrong way round.
  const filters = changeFilters(values, {});
  return {
    filters,
    isFiltered: Object.values(filters).some(Boolean),
    setFilters: (patch: Partial<AnalyticsFilters>) => void setValues(changeFilters(filters, patch)),
    reset: () => void setValues(null),
  };
}
