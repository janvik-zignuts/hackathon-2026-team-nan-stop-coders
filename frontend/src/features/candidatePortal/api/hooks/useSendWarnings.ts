import { useEffect, useState } from 'react';

import { WarningQueue } from '../../warningQueue';
import { attemptService } from '../attemptService';

/** Collects what the browser notices and sends it in small groups. See `WarningQueue`. */
export function useSendWarnings(attemptId: string) {
  const [queue] = useState(() => new WarningQueue(attemptId, (items) => attemptService.sendWarnings(attemptId, items)));
  useEffect(() => {
    // Also what an earlier visit could not send.
    void queue.flush();
    return () => void queue.flush();
  }, [queue]);
  return queue;
}
