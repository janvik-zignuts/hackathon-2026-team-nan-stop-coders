import { useQuery } from '@tanstack/react-query';

import { candidatePortalQueries } from '../candidatePortalQueries';

export const useCandidatePage = () => useQuery(candidatePortalQueries.me());
