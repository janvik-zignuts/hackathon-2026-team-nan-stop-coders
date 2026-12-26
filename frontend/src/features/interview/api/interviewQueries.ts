import { queryOptions } from '@tanstack/react-query';

import { INTERVIEW_KEY } from '@/lib/interviewKey';

import { interviewService } from './interviewService';

const all = INTERVIEW_KEY;
/** These requests use the candidate's cookie, not the session of a team member. */
export const CANDIDATE = { isCandidate: true };

export const interviewQueries = {
  all: () => all,
  /** Opening a link twice changes nothing, so it can be a query that runs when the page loads. */
  opened: (token: string) =>
    queryOptions({
      meta: CANDIDATE,
      queryKey: [...all, 'opened', token],
      queryFn: async ({ signal }) => {
        await interviewService.open({ token }, { signal });
        return true;
      },
      staleTime: Infinity,
    }),
  info: () =>
    queryOptions({
      meta: CANDIDATE,
      queryKey: [...all, 'info'],
      queryFn: ({ signal }) => interviewService.getInfo({ signal }),
    }),
  session: () =>
    queryOptions({
      meta: CANDIDATE,
      queryKey: [...all, 'session'],
      queryFn: ({ signal }) => interviewService.getSession({ signal }),
      staleTime: 0,
    }),
  /** Asking twice changes nothing, so it can be a query that repeats. */
  scan: (sessionId: string) =>
    queryOptions({
      meta: CANDIDATE,
      queryKey: [...all, 'scan', sessionId],
      queryFn: ({ signal }) => interviewService.checkScan({ signal }),
      staleTime: 0,
    }),
};
