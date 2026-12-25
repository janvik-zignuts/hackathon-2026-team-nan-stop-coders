import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

export const useProgress = (id: string) => useQuery(campaignQueries.progress(id));
