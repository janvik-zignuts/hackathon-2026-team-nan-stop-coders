import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

export const useCampaignProgress = (id: string) => useQuery(campaignQueries.progress(id));
