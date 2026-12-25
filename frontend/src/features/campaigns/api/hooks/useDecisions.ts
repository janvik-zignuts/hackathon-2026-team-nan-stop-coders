import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

export const useDecisions = (id: string) => useQuery(campaignQueries.decisions(id));
