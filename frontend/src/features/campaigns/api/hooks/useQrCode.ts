import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

export const useQrCode = (id: string) => useQuery(campaignQueries.qr(id));
