import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

export const useTemplates = () => useQuery(campaignQueries.templates());
