import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

export const useApplication = (id: string) => useQuery(campaignQueries.application(id));
