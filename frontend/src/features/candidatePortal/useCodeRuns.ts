import { useState } from 'react';

import { useRunCode } from './api/hooks/useRunCode';
import type { CodeAnswer, RunInput, RunResult } from './types';

type Finished = { input: RunInput; data?: RunResult; error?: Error };

const isOwnInput = ({ custom_input }: RunInput) => custom_input !== undefined;
const keyOf = (problem: number, isOwn: boolean) => `${problem}-${isOwn ? 'own' : 'examples'}`;

/**
 * The runs of a whole work task, so that switching the problem loses no result. The server runs one at a time for the
 * attempt, whichever problem it is.
 */
export function useCodeRuns(attemptId: string) {
  const run = useRunCode(attemptId);
  const [finished, setFinished] = useState<Partial<Record<string, Finished>>>({});
  const running = run.isPending ? run.variables : null;

  const start = (input: RunInput) => {
    const keep = (result: Omit<Finished, 'input'>) =>
      setFinished((current) => ({ ...current, [keyOf(input.problem, isOwnInput(input))]: { input, ...result } }));
    run.mutate(input, { onSuccess: (data) => keep({ data }), onError: (error) => keep({ error }) });
  };

  /** The runs of the code on the screen. A result of older code or another language is not shown any more. */
  return ({ problem, language, code }: CodeAnswer) => {
    const input = { problem, language, code };
    const read = (isOwn: boolean) => {
      const isPending = running?.problem === problem && isOwnInput(running) === isOwn;
      const last = finished[keyOf(problem, isOwn)];
      const isFresh = !isPending && last?.input.code === code && last.input.language === language;
      return {
        isPending,
        data: isFresh ? last.data : undefined,
        error: isFresh ? last.error : undefined,
        input: last?.input.custom_input,
      };
    };
    return {
      examples: read(false),
      own: read(true),
      /** The number of another problem that is running now. */
      waitsFor: running && running.problem !== problem ? running.problem : null,
      canRun: !running && !!code.trim(),
      runExamples: () => start(input),
      runOwn: (customInput: string) => start({ ...input, custom_input: customInput }),
    };
  };
}
export type ReadRuns = ReturnType<typeof useCodeRuns>;
export type CodeRuns = ReturnType<ReadRuns>;
