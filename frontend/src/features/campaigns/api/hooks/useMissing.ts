import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

export const useMissing = (id: string) => useQuery(campaignQueries.missing(id));
