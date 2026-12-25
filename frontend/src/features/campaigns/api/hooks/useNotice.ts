import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

export const useNotice = (id: string, jobId: string) => useQuery(campaignQueries.notice(id, jobId));
