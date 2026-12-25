import { useQuery } from '@tanstack/react-query';

import type { ResultsQuery } from '../../types';
import { campaignPeopleQueries } from '../campaignPeopleQueries';

export const useCampaignResults = (campaignId: string, query: ResultsQuery, isShown: boolean) =>
  useQuery(campaignPeopleQueries.results(campaignId, query, isShown));
