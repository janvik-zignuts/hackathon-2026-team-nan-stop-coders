import { queryOptions, skipToken } from '@tanstack/react-query';

import { ApiError } from '@/lib/api/errors';

import type { Discussion } from '../types';
import { reportsService, type CompareQuery } from './reportsService';

/** How often a report that is being made is read again. */
const POLL_MS = 5000;

/** Reading the answers is written in the history, so nothing may read them again by itself. */
export const ANSWERS_KEY = 'reportAnswers';

export const reportQueries = {
  all: () => ['reports'] as const,

  people: () =>
    queryOptions({
      queryKey: [...reportQueries.all(), 'people'],
      queryFn: ({ signal }) => reportsService.people({ signal }),
    }),

  detail: (id: string) =>
    queryOptions({
      queryKey: [...reportQueries.all(), 'detail', id],
      queryFn: ({ signal }) => reportsService.detail(id, { signal }),
      refetchInterval: ({ state: { data } }) => (data?.state === 'preparing' || data?.is_updating ? POLL_MS : false),
    }),

  decisions: (id: string) =>
    queryOptions({
      queryKey: [...reportQueries.all(), 'decisions', id],
      queryFn: ({ signal }) => reportsService.decisions(id, { signal }),
    }),

  answers: (id: string) =>
    queryOptions({
      queryKey: [ANSWERS_KEY, id],
      queryFn: ({ signal }) => reportsService.answers(id, { signal }),
      staleTime: Infinity,
      gcTime: 0,
    }),

  /** The scored group discussions of every voice interview. An interview without one answers 404. */
  discussions: (id: string) =>
    queryOptions({
      queryKey: [...reportQueries.all(), 'discussions', id],
      queryFn: async ({ signal }) => {
        const { items } = await reportsService.voiceInterviews(id, { signal });
        const found = await Promise.all(
          items.map(({ id: sessionId }) =>
            reportsService.discussion(sessionId, { signal }).catch((error: unknown): Discussion | null => {
              if (error instanceof ApiError && error.status === 404) return null;
              throw error;
            }),
          ),
        );
        return found.flatMap((discussion, index) =>
          discussion?.score?.competencies.length
            ? [{ id: items[index].id, topic: discussion.topic, points: discussion.score.competencies }]
            : [],
        );
      },
    }),

  /** null until the address names 2 to 4 people. */
  compare: (query: CompareQuery | null) =>
    queryOptions({
      queryKey: [...reportQueries.all(), 'compare', query],
      queryFn: query ? ({ signal }) => reportsService.compare(query, { signal }) : skipToken,
    }),

  transcript: (candidateId: string) =>
    queryOptions({
      queryKey: [...reportQueries.all(), 'transcript', candidateId],
      queryFn: ({ signal }) => reportsService.transcript(candidateId, { signal }),
    }),
};
