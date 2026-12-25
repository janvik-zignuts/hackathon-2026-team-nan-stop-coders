import { useQuery } from '@tanstack/react-query';

import { interviewQueries } from '../interviewQueries';

const CHECK_EVERY_MS = 3000;

/** With `untilSaved`, asks again until the interview is closed on the server. */
export const useInterviewSession = ({ untilSaved = false } = {}) =>
  useQuery({
    ...interviewQueries.session(),
    refetchInterval: ({ state }) => {
      const status = state.data?.status;
      return untilSaved && (status === 'ready' || status === 'live') ? CHECK_EVERY_MS : false;
    },
  });
