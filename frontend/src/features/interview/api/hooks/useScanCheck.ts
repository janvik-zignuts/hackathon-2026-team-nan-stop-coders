import { useQuery } from '@tanstack/react-query';

import type { ScanTask } from '../../types';
import { interviewQueries } from '../interviewQueries';

type ScanCheckOptions = {
  sessionId: string;
  /** Null when the hiring team did not ask for a look around the room. */
  scan: ScanTask | null;
  /** The server can only look once the page is in the room. */
  isOn: boolean;
};

/** Asks about the look around the room until the interviewer is on the way. Each check can also send them. */
export const useScanCheck = ({ sessionId, scan, isOn }: ScanCheckOptions) =>
  useQuery({
    ...interviewQueries.scan(sessionId),
    enabled: scan !== null && isOn,
    refetchInterval: ({ state }) =>
      scan === null || state.data?.is_interviewer_sent ? false : scan.check_every_seconds * 1000,
    // Turning a laptop can hide the page, and without the checks nobody comes.
    refetchIntervalInBackground: true,
  });
