'use client';

import { toast } from 'sonner';

import { useCodingTest } from './api/hooks/useCodingTest';
import { useProblems } from './api/hooks/useProblems';
import { useSetTestProblems } from './api/hooks/useSetTestProblems';
import type { ProblemSummary } from './types';

/** The library and the test's problems in order, with a way to change them. Both coding pages share it. */
export function useTestProblems() {
  const library = useProblems();
  const test = useCodingTest();
  const setTestProblems = useSetTestProblems();

  const data = library.data &&
    test.data && {
      library: library.data,
      test: test.data,
      chosen: test.data.problemIds
        .map((id) => library.data.find((problem) => problem.id === id))
        .filter((problem): problem is ProblemSummary => !!problem),
    };

  return {
    data,
    error: library.error ?? test.error,
    refetch: () => void Promise.all([library.refetch(), test.refetch()]),
    setProblemIds: (ids: string[]) => setTestProblems.mutate(ids, { onError: (error) => toast.error(error.message) }),
  };
}
