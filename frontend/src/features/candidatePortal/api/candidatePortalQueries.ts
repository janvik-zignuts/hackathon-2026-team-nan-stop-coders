import { queryOptions } from '@tanstack/react-query';

import { candidatePortalService } from './candidatePortalService';

export const candidatePortalQueries = {
  all: () => ['candidatePortal'] as const,

  campaign: (slug: string) =>
    queryOptions({
      queryKey: [...candidatePortalQueries.all(), 'campaign', slug],
      queryFn: ({ signal }) => candidatePortalService.campaign(slug, { signal }),
    }),

  me: () =>
    queryOptions({
      queryKey: [...candidatePortalQueries.all(), 'me'],
      queryFn: ({ signal }) => candidatePortalService.me({ signal }),
      // A 401 here says nothing about the team's login (see `queryClient.ts`).
      meta: { isCandidate: true },
    }),
};
