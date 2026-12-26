import { useRunCode } from './api/hooks/useRunCode';
import type { CodeLanguage } from './types';

type CodeRunsOptions = { attemptId: string; language: CodeLanguage; code: string };

/** Runs of the code on the screen. A result of older code or another language is not shown any more. */
export function useCodeRuns({ attemptId, language, code }: CodeRunsOptions) {
  const examples = useRunCode(attemptId);
  const own = useRunCode(attemptId);
  const input = { language, code };

  const resultOf = ({ variables, data, error, isPending }: typeof examples) => {
    const isFresh = variables?.code === code && variables.language === language;
    return { isPending, data: isFresh ? data : undefined, error: isFresh ? error : null };
  };

  return {
    examples: resultOf(examples),
    own: { ...resultOf(own), input: own.variables?.custom_input },
    // The server runs one at a time.
    canRun: !examples.isPending && !own.isPending && !!code.trim(),
    runExamples: () => examples.mutate(input),
    runOwn: (customInput: string) => own.mutate({ ...input, custom_input: customInput }),
  };
}
export type CodeRuns = ReturnType<typeof useCodeRuns>;
