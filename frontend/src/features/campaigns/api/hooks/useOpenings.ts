import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

export const useOpenings = () => useQuery(campaignQueries.openings());
