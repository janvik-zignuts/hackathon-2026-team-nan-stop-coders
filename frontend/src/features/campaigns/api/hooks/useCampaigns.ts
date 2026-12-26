import { useQuery } from '@tanstack/react-query';

import type { CampaignListQuery } from '../../types';
import { campaignQueries } from '../campaignsQueries';

export const useCampaigns = (filters: CampaignListQuery) => useQuery(campaignQueries.list(filters));
