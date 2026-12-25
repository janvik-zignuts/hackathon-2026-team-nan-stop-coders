import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

export const useSavedPositions = (query: { search: string; page: number; page_size: number }) =>
  useQuery(campaignQueries.savedPositions(query));
