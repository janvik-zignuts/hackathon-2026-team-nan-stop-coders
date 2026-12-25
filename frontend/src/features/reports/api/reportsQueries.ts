import { keepPreviousData, queryOptions, skipToken, type QueryClient } from '@tanstack/react-query';

import { ApiError } from '@/lib/api/errors';
import { CAMPAIGN_KEYS } from '@/lib/campaigns/keys';

import type { BackgroundJob, PageQuery, PreviewBody, Resume } from '../types';
import { isWorking } from '../rules';
import { reportsService, type CompareQuery } from './reportsService';

const RESUME_POLL_MS = 5_000;
/** Then the reading takes unusually long, and the next visit asks again. */
const MAX_RESUME_POLLS = 60;

const pollWhileWorking = (job: BackgroundJob | null | undefined) => isWorking(job) && RESUME_POLL_MS;

export const reportQueries = {
  /** Shared with the other campaign screens, which invalidate it. */
  all: (id: string) => CAMPAIGN_KEYS.application(id),

  detail: (id: string) =>
    queryOptions({
      queryKey: [...reportQueries.all(id), 'detail'],
      queryFn: ({ signal }) => reportsService.detail(id, { signal }),
      refetchInterval: ({ state }) => pollWhileWorking(state.data?.recommendation_job),
    }),

  /** The API records every request as someone opening the answers, so nothing asks for them in the background. */
  answers: (id: string) =>
    queryOptions({
      queryKey: [...reportQueries.all(id), 'answers'],
      queryFn: ({ signal }) => reportsService.answers(id, { signal }),
      staleTime: 5 * 60_000,
      refetchOnWindowFocus: false,
      refetchOnReconnect: false,
    }),

  warnings: (id: string) =>
    queryOptions({
      queryKey: [...reportQueries.all(id), 'warnings'],
      queryFn: ({ signal }) => reportsService.warnings(id, { signal }),
    }),

  ratings: (id: string) =>
    queryOptions({
      queryKey: [...reportQueries.all(id), 'ratings'],
      queryFn: ({ signal }) => reportsService.ratings(id, { signal }),
    }),

  notes: (id: string, query: PageQuery) =>
    queryOptions({
      queryKey: [...reportQueries.all(id), 'notes', query],
      queryFn: ({ signal }) => reportsService.notes(id, query, { signal }),
      placeholderData: keepPreviousData,
    }),

  decisions: (id: string, query: PageQuery) =>
    queryOptions({
      queryKey: [...reportQueries.all(id), 'decisions', query],
      queryFn: ({ signal }) => reportsService.decisions(id, query, { signal }),
      placeholderData: keepPreviousData,
    }),

  history: (id: string, query: PageQuery) =>
    queryOptions({
      queryKey: [...reportQueries.all(id), 'history', query],
      queryFn: ({ signal }) => reportsService.history(id, query, { signal }),
      placeholderData: keepPreviousData,
    }),

  messages: (id: string, query: PageQuery) =>
    queryOptions({
      queryKey: [...reportQueries.all(id), 'messages', query],
      queryFn: ({ signal }) => reportsService.messages(id, query, { signal }),
      placeholderData: keepPreviousData,
    }),

  /** null when this person has no resume. Asked again while the resume is being read. */
  resume: (id: string) =>
    queryOptions({
      queryKey: [...reportQueries.all(id), 'resume'],
      queryFn: async ({ signal }): Promise<Resume | null> => {
        try {
          return await reportsService.resume(id, { signal });
        } catch (error) {
          if (error instanceof ApiError && error.status === 404) return null;
          throw error;
        }
      },
      refetchInterval: ({ state }) =>
        state.data?.match_status === 'waiting' && state.dataUpdateCount < MAX_RESUME_POLLS && RESUME_POLL_MS,
    }),

  /** Needs `candidates.update`. */
  resumeQuestions: (id: string) =>
    queryOptions({
      queryKey: [...reportQueries.all(id), 'resumeQuestions'],
      queryFn: ({ signal }) => reportsService.resumeQuestions(id, { signal }),
      refetchInterval: ({ state }) => state.data?.status === 'preparing' && pollWhileWorking(state.data.job),
    }),

  /** null until the address names 2 to 4 people. */
  compare: (query: CompareQuery | null) =>
    queryOptions({
      queryKey: [...CAMPAIGN_KEYS.people(query?.campaignId ?? ''), 'compare', query],
      queryFn: query ? ({ signal }) => reportsService.compare(query, { signal }) : skipToken,
    }),

  /** null means that no email is sent, or that its interview time is not complete yet. */
  messagePreview: (id: string, body: PreviewBody | null) =>
    queryOptions({
      queryKey: [...reportQueries.all(id), 'messagePreview', body],
      queryFn: body ? ({ signal }) => reportsService.previewMessage(id, body, { signal }) : skipToken,
    }),
};

/**
 * Loads the report again, and every other screen that shows this person.
 * The answers are only marked as old, because each request for them is recorded: `withAnswers` loads them too.
 */
export function refreshReport(queryClient: QueryClient, id: string, withAnswers = false) {
  const campaignId = queryClient.getQueryData(reportQueries.detail(id).queryKey)?.campaign_id;
  const answersKey = reportQueries.answers(id).queryKey;
  const isAnswers = (key: readonly unknown[]) => key[answersKey.length - 1] === 'answers';

  void queryClient.invalidateQueries({ queryKey: answersKey, refetchType: withAnswers ? 'active' : 'none' });
  void queryClient.invalidateQueries({ queryKey: CAMPAIGN_KEYS.candidates });
  void queryClient.invalidateQueries({ queryKey: CAMPAIGN_KEYS.dashboard });
  if (campaignId) {
    void queryClient.invalidateQueries({ queryKey: CAMPAIGN_KEYS.people(campaignId) });
    void queryClient.invalidateQueries({ queryKey: CAMPAIGN_KEYS.results(campaignId) });
  }
  return queryClient.invalidateQueries({
    queryKey: reportQueries.all(id),
    predicate: ({ queryKey }) => !isAnswers(queryKey),
  });
}
