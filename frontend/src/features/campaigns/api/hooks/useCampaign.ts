import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

export const useCampaign = (id: string) => useQuery(campaignQueries.detail(id));
