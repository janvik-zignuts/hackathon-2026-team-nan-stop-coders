import { useQuery } from '@tanstack/react-query';

import type { AnalyticsFilters } from '@/lib/analyticsFilters';

import { campaignQueries } from '../campaignsQueries';

export const useCampaignResults = (id: string, filters: AnalyticsFilters) =>
  useQuery(campaignQueries.results(id, filters));
