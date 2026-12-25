import { useMutation } from '@tanstack/react-query';

import type { CodeLanguage } from '../../types';
import { attemptService } from '../attemptService';

const POLL_MS = 1000;

type RunInput = { language: CodeLanguage; code: string; custom_input?: string };

/** Starts the run and waits for its result. The server ends every run after a few minutes. */
async function runAndWait(id: string, input: RunInput) {
  let run = await attemptService.run(id, input);
  while (run.status === 'running') {
    await new Promise((resolve) => setTimeout(resolve, POLL_MS));
    run = await attemptService.runResult(id, run.id);
  }
  return run;
}

export const useRunCode = (id: string) =>
  useMutation({
    mutationFn: (input: RunInput) => runAndWait(id, input),
    meta: { isCandidate: true },
  });
