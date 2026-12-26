import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

export const useCampaignQr = (id: string) => useQuery(campaignQueries.qr(id));
