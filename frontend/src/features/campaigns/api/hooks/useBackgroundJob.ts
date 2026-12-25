import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

export const useBackgroundJob = (id: string | null) => useQuery(campaignQueries.backgroundJob(id));
