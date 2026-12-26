import { useMutation } from '@tanstack/react-query';

import { workTaskService, type ProjectRunKind } from '../workTaskService';

const POLL_MS = 1000;

/** Saves, starts the tests or the preview, and waits for the result. The server ends every run after a few minutes. */
async function runAndWait(attemptId: string, kind: ProjectRunKind, saveFirst: () => Promise<unknown>) {
  await saveFirst();
  let run = await workTaskService.startRun(attemptId, kind);
  while (run.status === 'running') {
    await new Promise((resolve) => setTimeout(resolve, POLL_MS));
    run = await workTaskService.run(attemptId, run.id);
  }
  return run;
}

/** `saveFirst`: the server runs what is saved, not what is on the screen. */
export const useProjectRun = (attemptId: string, kind: ProjectRunKind, saveFirst: () => Promise<unknown>) =>
  useMutation({
    mutationFn: () => runAndWait(attemptId, kind, saveFirst),
    meta: { isCandidate: true },
  });
