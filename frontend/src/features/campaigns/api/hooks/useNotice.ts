import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

/** What candidates of one position read. */
export const useNotice = (id: string, jobId: string) => useQuery(campaignQueries.notice(id, jobId));
