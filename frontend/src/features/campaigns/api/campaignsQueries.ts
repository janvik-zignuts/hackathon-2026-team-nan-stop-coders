import { keepPreviousData, queryOptions, skipToken } from '@tanstack/react-query';

import type { AnalyticsFilters } from '@/lib/analyticsFilters';

import {
  campaignsService,
  type ApplicationListParams,
  type BoardParams,
  type CampaignListParams,
  type SavedQuestionParams,
} from './campaignsService';

/** AI work is asked about this often until it is done. */
const POLL_MS = 2500;

export const campaignQueries = {
  all: () => ['campaigns'] as const,
  lists: () => [...campaignQueries.all(), 'list'] as const,

  list: (params: CampaignListParams) =>
    queryOptions({
      queryKey: [...campaignQueries.lists(), params],
      queryFn: ({ signal }) => campaignsService.list(params, { signal }),
      placeholderData: keepPreviousData,
    }),

  templates: () =>
    queryOptions({
      queryKey: [...campaignQueries.all(), 'templates'],
      queryFn: ({ signal }) => campaignsService.templates({ signal }),
    }),

  detail: (id: string) =>
    queryOptions({
      queryKey: [...campaignQueries.all(), 'detail', id],
      queryFn: ({ signal }) => campaignsService.detail(id, { signal }),
      // Read again while AI prepares a job, so the screen shows when it is ready.
      refetchInterval: ({ state }) =>
        state.data?.setup?.jobs.some((job) => job.preparation === 'working') ? POLL_MS : false,
    }),

  openings: () =>
    queryOptions({
      queryKey: [...campaignQueries.all(), 'openings'],
      queryFn: ({ signal }) => campaignsService.openings({ signal }),
    }),

  backgroundJob: (id: string | null) =>
    queryOptions({
      queryKey: [...campaignQueries.all(), 'backgroundJob', id],
      queryFn: id ? ({ signal }) => campaignsService.backgroundJob(id, { signal }) : skipToken,
      refetchInterval: ({ state }) => {
        const status = state.data?.status;
        return status === 'done' || status === 'failed' ? false : POLL_MS;
      },
    }),

  /** With `version`, it is read again when the campaign changes, such as when AI finishes a job. */
  missing: (id: string, version?: string) =>
    queryOptions({
      queryKey: [...campaignQueries.all(), 'missing', id, ...(version ? [version] : [])],
      queryFn: ({ signal }) => campaignsService.missing(id, { signal }),
      // Every other change can add or remove a line.
      staleTime: 0,
    }),

  questions: (id: string, jobId: string) =>
    queryOptions({
      queryKey: [...campaignQueries.all(), 'questions', id, jobId],
      queryFn: ({ signal }) => campaignsService.questions(id, jobId, { signal }),
    }),

  qr: (id: string) =>
    queryOptions({
      queryKey: [...campaignQueries.all(), 'qr', id],
      queryFn: ({ signal }) => campaignsService.qr(id, { signal }),
      staleTime: Infinity,
    }),

  progress: (id: string) =>
    queryOptions({
      queryKey: [...campaignQueries.all(), 'progress', id],
      queryFn: ({ signal }) => campaignsService.progress(id, { signal }),
    }),

  results: (id: string, filters: AnalyticsFilters) =>
    queryOptions({
      queryKey: [...campaignQueries.all(), 'results', id, filters],
      queryFn: ({ signal }) => campaignsService.results(id, filters, { signal }),
      placeholderData: keepPreviousData,
    }),

  applications: (id: string, params: ApplicationListParams) =>
    queryOptions({
      queryKey: [...campaignQueries.all(), 'applications', id, params],
      queryFn: ({ signal }) => campaignsService.applications(id, params, { signal }),
      placeholderData: keepPreviousData,
    }),

  application: (id: string) =>
    queryOptions({
      queryKey: [...campaignQueries.all(), 'application', id],
      queryFn: ({ signal }) => campaignsService.application(id, { signal }),
    }),

  decisions: (id: string) =>
    queryOptions({
      queryKey: [...campaignQueries.all(), 'decisions', id],
      queryFn: ({ signal }) => campaignsService.decisions(id, { signal }),
    }),

  board: (id: string, params: BoardParams) =>
    queryOptions({
      queryKey: [...campaignQueries.all(), 'board', id, params],
      queryFn: ({ signal }) => campaignsService.board(id, params, { signal }),
      placeholderData: keepPreviousData,
    }),

  savedQuestions: (params: SavedQuestionParams) =>
    queryOptions({
      queryKey: [...campaignQueries.all(), 'savedQuestions', params],
      queryFn: ({ signal }) => campaignsService.savedQuestions(params, { signal }),
      placeholderData: keepPreviousData,
    }),

  notice: (id: string, jobId: string) =>
    queryOptions({
      queryKey: [...campaignQueries.all(), 'notice', id, jobId],
      queryFn: ({ signal }) => campaignsService.notice(id, jobId, { signal }),
    }),

  reviewerOptions: (id: string) =>
    queryOptions({
      queryKey: [...campaignQueries.all(), 'reviewerOptions', id],
      queryFn: ({ signal }) => campaignsService.reviewerOptions(id, { signal }),
    }),
};
