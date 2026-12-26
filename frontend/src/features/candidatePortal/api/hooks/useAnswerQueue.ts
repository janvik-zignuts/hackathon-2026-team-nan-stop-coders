import { useEffect, useState } from 'react';

import { AnswerQueue, type SaveState } from '../../answerQueue';
import type { AnswerValue } from '../../types';
import { attemptService } from '../attemptService';

/** Saves answers while the candidate works. See `AnswerQueue` for the rules. */
export function useAnswerQueue(attemptId: string) {
  const [saveState, setSaveState] = useState<SaveState>('saved');
  const [queue] = useState(
    () =>
      new AnswerQueue<AnswerValue>(
        (questionId, value) => attemptService.saveAnswer(attemptId, questionId, value),
        setSaveState,
      ),
  );
  // What is still waiting goes out when the candidate leaves the page inside the app.
  useEffect(() => () => void queue.flush().catch(() => {}), [queue]);
  return { queue, saveState };
}
