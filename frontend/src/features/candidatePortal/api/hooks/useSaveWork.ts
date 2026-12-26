import { useEffect, useState } from 'react';

import { AnswerQueue, type SaveState } from '../../answerQueue';
import type { WorkSave } from '../../types';
import { workTaskService } from '../workTaskService';

/** One save holds everything, also all files of a project, so it waits longer than one answer of a test. */
const TYPING_MS = 2000;
const ALL = 'work';

/** Saves the work while the candidate writes. See `AnswerQueue` for the rules. */
export function useSaveWork(attemptId: string) {
  const [saveState, setSaveState] = useState<SaveState>('saved');
  const [queue] = useState(
    () => new AnswerQueue<WorkSave>((_, work) => workTaskService.save(attemptId, work), setSaveState, TYPING_MS),
  );
  // What is still waiting goes out when the candidate leaves the page inside the app.
  useEffect(() => () => void queue.flush().catch(() => {}), [queue]);

  return {
    saveState,
    save: (work: WorkSave) => queue.put(ALL, work, true),
    /** Throws when it could not be saved. */
    saveNow: (work?: WorkSave) => {
      if (work) queue.put(ALL, work, false);
      return queue.flush();
    },
  };
}
