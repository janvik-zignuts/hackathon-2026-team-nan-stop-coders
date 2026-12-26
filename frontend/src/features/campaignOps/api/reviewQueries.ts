import { keepPreviousData, queryOptions } from '@tanstack/react-query';

import { ApiError } from '@/lib/api/errors';

import { campaignQueries } from './campaignsQueries';
import { reviewService, type DeletionListParams, type MessageListParams, type PageParams } from './reviewService';

const RESUME_POLL_MS = 3000;

/** Under the campaigns' key, so that a decision or an upload also reads these again. */
export const reviewQueries = {
  all: () => [...campaignQueries.all(), 'review'] as const,

  /** null when the person sent no resume. */
  resume: (id: string) =>
    queryOptions({
      queryKey: [...reviewQueries.all(), 'resume', id],
      queryFn: ({ signal }) =>
        reviewService.resume(id, { signal }).catch((error: unknown) => {
          if (error instanceof ApiError && error.status === 404) return null;
          throw error;
        }),
      refetchInterval: ({ state }) => (state.data?.match_status === 'waiting' ? RESUME_POLL_MS : false),
    }),

  /**
   * Has a key of its own and is read once while it is on the screen: the server writes "Answers opened" in the
   * application's history each time.
   */
  answers: (id: string) =>
    queryOptions({
      queryKey: ['campaignAnswers', id],
      queryFn: ({ signal }) => reviewService.answers(id, { signal }),
      staleTime: Infinity,
      gcTime: 0,
    }),

  warnings: (id: string) =>
    queryOptions({
      queryKey: [...reviewQueries.all(), 'warnings', id],
      queryFn: ({ signal }) => reviewService.warnings(id, { signal }),
    }),

  ratings: (id: string) =>
    queryOptions({
      queryKey: [...reviewQueries.all(), 'ratings', id],
      queryFn: ({ signal }) => reviewService.ratings(id, { signal }),
    }),

  notes: (id: string, params: PageParams) =>
    queryOptions({
      queryKey: [...reviewQueries.all(), 'notes', id, params],
      queryFn: ({ signal }) => reviewService.notes(id, params, { signal }),
      placeholderData: keepPreviousData,
    }),

  history: (id: string, params: PageParams) =>
    queryOptions({
      queryKey: [...reviewQueries.all(), 'history', id, params],
      queryFn: ({ signal }) => reviewService.history(id, params, { signal }),
      placeholderData: keepPreviousData,
    }),

  interviewWindow: (id: string) =>
    queryOptions({
      queryKey: [...reviewQueries.all(), 'interviewWindow', id],
      queryFn: ({ signal }) => reviewService.interviewWindow(id, { signal }),
    }),

  messages: (params: MessageListParams) =>
    queryOptions({
      queryKey: [...reviewQueries.all(), 'messages', params],
      queryFn: ({ signal }) => reviewService.messages(params, { signal }),
      placeholderData: keepPreviousData,
    }),

  deletionRequests: (params: DeletionListParams) =>
    queryOptions({
      queryKey: [...reviewQueries.all(), 'deletionRequests', params],
      queryFn: ({ signal }) => reviewService.deletionRequests(params, { signal }),
      placeholderData: keepPreviousData,
    }),

  homeActions: () =>
    queryOptions({
      queryKey: [...reviewQueries.all(), 'homeActions'],
      queryFn: ({ signal }) => reviewService.homeActions({ signal }),
    }),
};
