import { queryOptions } from '@tanstack/react-query';

import { attemptService } from './attemptService';
import { candidatePortalQueries } from './candidatePortalQueries';

/** The server pauses an interview after 20 seconds without contact. */
const CONTACT_MS = 10_000;

// See `candidatePortalQueries.me`: a candidate's 401 is not the team's.
const meta = { isCandidate: true };

export const attemptQueries = {
  all: () => [...candidatePortalQueries.all(), 'attempt'] as const,

  notice: (stepId: string) =>
    queryOptions({
      queryKey: [...attemptQueries.all(), 'notice', stepId],
      queryFn: ({ signal }) => attemptService.notice(stepId, { signal }),
      meta,
    }),

  /**
   * Read once for each visit: afterwards the screen holds the newer answers. Always read again on the next visit,
   * so an old copy never replaces them.
   */
  attempt: (id: string) =>
    queryOptions({
      queryKey: [...attemptQueries.all(), 'one', id],
      queryFn: ({ signal }) => attemptService.attempt(id, { signal }),
      staleTime: Infinity,
      gcTime: 0,
      meta,
    }),

  interview: (id: string) =>
    queryOptions({
      queryKey: [...attemptQueries.all(), 'interview', id],
      queryFn: ({ signal }) => attemptService.interview(id, { signal }),
      staleTime: Infinity,
      gcTime: 0,
      meta,
    }),

  /** Tells the server that the candidate is still there. Its answer moves the clock after a lost connection. */
  contact: (id: string) =>
    queryOptions({
      queryKey: [...attemptQueries.all(), 'contact', id],
      queryFn: ({ signal }) => attemptService.heartbeat(id, { signal }),
      refetchInterval: ({ state }) =>
        state.data?.state === 'submitted' || state.data?.state === 'needs_team' ? false : CONTACT_MS,
      refetchIntervalInBackground: true,
      // Offline it should fail and say so, not wait in silence.
      networkMode: 'always',
      retry: false,
      staleTime: 0,
      gcTime: 0,
      meta,
    }),

  warnings: (id: string) =>
    queryOptions({
      queryKey: [...attemptQueries.all(), 'warnings', id],
      queryFn: ({ signal }) => attemptService.warnings(id, { signal }),
      staleTime: 0,
      meta,
    }),
};
