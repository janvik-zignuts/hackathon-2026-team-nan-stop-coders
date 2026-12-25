'use client';

import { useQueryStates } from 'nuqs';

import { codingReportSearchParams } from './searchParams';

export function useOpenProblem() {
  const [{ problem }, setParams] = useQueryStates(codingReportSearchParams);
  return { problemId: problem, openProblem: (id: string) => setParams({ problem: id }, { history: 'push' }) };
}
