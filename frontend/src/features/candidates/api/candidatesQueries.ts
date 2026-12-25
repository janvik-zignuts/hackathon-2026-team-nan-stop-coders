import { keepPreviousData, queryOptions, skipToken } from '@tanstack/react-query';

import type { CandidateListQuery, ImportRow } from '../types';
import { candidatesService } from './candidatesService';

/** Often at first, then less, for about 15 minutes in all. `count` is how many answers came. */
function getPollDelay(count: number): number | false {
  if (count < 12) return 3_000;
  if (count < 30) return 5_000;
  return count < 82 ? 15_000 : false;
}

/** The link of a preview works for 5 minutes. */
const PREVIEW_STALE_MS = 4 * 60_000;

export const candidateQueries = {
  all: () => ['candidates'] as const,
  lists: () => [...candidateQueries.all(), 'list'] as const,

  list: (query: CandidateListQuery) =>
    queryOptions({
      queryKey: [...candidateQueries.lists(), query],
      queryFn: ({ signal }) => candidatesService.list(query, { signal }),
      placeholderData: keepPreviousData,
    }),

  detail: (id: string) =>
    queryOptions({
      queryKey: [...candidateQueries.all(), 'detail', id],
      queryFn: ({ signal }) => candidatesService.detail(id, { signal }),
    }),

  /** The resume compared with the job. Asked again while the resume is being read. */
  resumeMatch: (id: string, hasResume: boolean) =>
    queryOptions({
      queryKey: [...candidateQueries.all(), 'resumeMatch', id],
      queryFn: hasResume ? ({ signal }) => candidatesService.resumeMatch(id, { signal }) : skipToken,
      refetchInterval: ({ state }) => state.data?.match_status === 'waiting' && getPollDelay(state.dataUpdateCount),
    }),

  /** Uploaded resumes. One request for all of them, repeated while any is being read. */
  readings: (ids: readonly string[]) =>
    queryOptions({
      queryKey: [...candidateQueries.all(), 'readings', ids],
      queryFn: ids.length ? ({ signal }) => candidatesService.readings(ids, { signal }) : skipToken,
      refetchInterval: ({ state }) =>
        !!state.data?.some(({ status }) => status === 'waiting') && getPollDelay(state.dataUpdateCount),
      placeholderData: keepPreviousData,
    }),

  /** Never prefetch it: every request is recorded as someone opening the file. */
  readingPreview: (id: string, isReady: boolean) =>
    queryOptions({
      queryKey: [...candidateQueries.all(), 'readingPreview', id],
      queryFn: isReady ? ({ signal }) => candidatesService.readingPreview(id, { signal }) : skipToken,
      staleTime: PREVIEW_STALE_MS,
      gcTime: PREVIEW_STALE_MS,
      // A new link would load the open file again and lose the place in it.
      refetchOnWindowFocus: false,
      refetchOnReconnect: false,
    }),

  importCheck: (rows: readonly ImportRow[]) =>
    queryOptions({
      queryKey: [...candidateQueries.all(), 'importCheck', rows],
      queryFn: ({ signal }) => candidatesService.checkImport(rows, { signal }),
      placeholderData: keepPreviousData,
    }),

  // An empty ID means that no job is chosen yet, so no request is sent.
  jobSkills: (jobId: string) =>
    queryOptions({
      queryKey: [...candidateQueries.all(), 'jobSkills', jobId],
      queryFn: jobId ? ({ signal }) => candidatesService.jobSkills(jobId, { signal }) : skipToken,
    }),

  openJobs: () =>
    queryOptions({
      queryKey: [...candidateQueries.all(), 'openJobs'],
      queryFn: ({ signal }) => candidatesService.openJobs({ signal }),
    }),
};
