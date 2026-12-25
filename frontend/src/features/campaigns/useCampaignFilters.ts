'use client';

import { useQueryStates } from 'nuqs';

import { campaignListSearchParams, type CampaignFilters } from './searchParams';

export function useCampaignFilters() {
  const [filters, setParams] = useQueryStates(campaignListSearchParams);
  return {
    filters,
    setFilters: (patch: Partial<CampaignFilters>) => void setParams(patch, { history: 'replace' }),
    /** Keeps the order: it hides nothing. */
    clear: () => void setParams({ search: null, status: null }, { history: 'replace' }),
  };
}
