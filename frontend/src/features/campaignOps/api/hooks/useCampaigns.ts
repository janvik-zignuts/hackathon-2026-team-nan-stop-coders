import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';
import type { CampaignListParams } from '../campaignsService';

export const useCampaigns = (params: CampaignListParams) => useQuery(campaignQueries.list(params));
