import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

export const useSavedPosition = (id: string) => useQuery(campaignQueries.savedPosition(id));
