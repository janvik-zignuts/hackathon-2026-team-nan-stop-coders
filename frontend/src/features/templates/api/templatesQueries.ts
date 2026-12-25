import { queryOptions } from '@tanstack/react-query';

import { templatesService } from './templatesService';

export const templateQueries = {
  all: () => ['templates'] as const,

  current: () =>
    queryOptions({
      queryKey: [...templateQueries.all(), 'current'],
      queryFn: ({ signal }) => templatesService.current({ signal }),
    }),

  starters: () =>
    queryOptions({
      queryKey: [...templateQueries.all(), 'starters'],
      queryFn: ({ signal }) => templatesService.starters({ signal }),
      staleTime: Infinity,
    }),

  question: (id: string) =>
    queryOptions({
      queryKey: [...templateQueries.all(), 'question', id],
      queryFn: ({ signal }) => templatesService.question(id, { signal }),
    }),
};
