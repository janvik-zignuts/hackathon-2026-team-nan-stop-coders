import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

export const useMissing = (id: string, version?: string) => useQuery(campaignQueries.missing(id, version));
