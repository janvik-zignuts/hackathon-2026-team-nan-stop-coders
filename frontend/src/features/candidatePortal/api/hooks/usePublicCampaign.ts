import { useQuery } from '@tanstack/react-query';

import { candidatePortalQueries } from '../candidatePortalQueries';

export const usePublicCampaign = (slug: string) => useQuery(candidatePortalQueries.campaign(slug));
