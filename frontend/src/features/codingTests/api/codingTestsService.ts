import { DEMO_CODING_REPORTS, DEMO_CODING_TEST, DEMO_PROBLEMS, DEMO_RECIPIENTS } from '@/constants/demo/codingTests';
import { ApiError } from '@/lib/api/errors';
import { demoResponse } from '@/lib/demo/demoResponse';

import type { CodingTestInput, ProblemInput } from '../schema';
import type { CodingProblem, CodingReport, CodingTest, ProblemSummary, SolvedProblem, TestRecipient } from '../types';
import { DEMO_SOLVERS } from './demoSolvers';

type RequestOptions = { signal?: AbortSignal };

type RunChecksVariables = {
  /** Missing while the problem is new. */
  problemId?: string;
  inputName: string;
  modelAnswer: string;
  checks: { input: string; expected: string }[];
};
type SaveProblemVariables = { id?: string; input: ProblemInput };

// Demo data until the API is ready. Changes last until the page is reloaded.
let problems = DEMO_PROBLEMS;
let test = DEMO_CODING_TEST;
let reports = DEMO_CODING_REPORTS;

const toSummary = ({ id, name, topic, level, minutes, checks }: (typeof problems)[number]): ProblemSummary => ({
  id,
  name,
  topic,
  level,
  minutes,
  checkCount: checks.length,
});

/** Spaces do not count: "[1, 2]" equals "[1,2]". */
function normalise(answer: string): string {
  try {
    return JSON.stringify(JSON.parse(answer));
  } catch {
    return answer.trim();
  }
}

/** Nothing typed on the page is ever run. A problem without a demo solver passes once its inputs can be read. */
function runCheck(
  { problemId, inputName }: RunChecksVariables,
  { input, expected }: RunChecksVariables['checks'][number],
): string | null {
  const solve = problemId ? DEMO_SOLVERS[problemId] : undefined;
  try {
    const args = JSON.parse(`[${input}]`) as never[];
    if (!solve) return expected.trim() ? null : 'Needs an answer';
    const answer = JSON.stringify(solve(...args));
    return answer === normalise(expected) ? null : `Gives ${answer}`;
  } catch {
    return `Check the ${inputName.toLowerCase()}`;
  }
}

function updateReport(candidateId: string, change: (report: CodingReport) => CodingReport): Promise<CodingReport> {
  const report = reports.find((item) => item.candidateId === candidateId);
  if (!report) return Promise.reject(new ApiError(404, 'This coding test was not found.'));
  const next = change(report);
  reports = reports.map((item) => (item === report ? next : item));
  return demoResponse(next);
}

export const codingTestsService = {
  problems: (options?: RequestOptions): Promise<ProblemSummary[]> => demoResponse(problems.map(toSummary), options),

  problem: async (id: string, options?: RequestOptions): Promise<CodingProblem> => {
    const problem = problems.find((item) => item.id === id);
    if (!problem) throw new ApiError(404, 'This problem was not found.');
    return demoResponse({ ...problem, usedInTests: test.problemIds.includes(id) ? 1 : 0 }, options);
  },

  /** One message for each check, or null when the model answer matches. */
  runChecks: (variables: RunChecksVariables): Promise<(string | null)[]> =>
    demoResponse(
      variables.checks.map((check) => runCheck(variables, check)),
      { delayMs: 600 },
    ),

  saveProblem: ({ id, input }: SaveProblemVariables): Promise<ProblemSummary> => {
    const existing = problems.find((item) => item.id === id);
    const problem = {
      inputName: 'Input',
      inputHint: '',
      ...existing,
      ...input,
      id: existing?.id ?? crypto.randomUUID(),
      minutes: Number(input.minutes),
    };
    problems = existing ? problems.map((item) => (item === existing ? problem : item)) : [...problems, problem];
    return demoResponse(toSummary(problem));
  },

  test: (options?: RequestOptions): Promise<CodingTest> => demoResponse(test, options),

  setTestProblems: (problemIds: string[]): Promise<CodingTest> => {
    test = { ...test, problemIds };
    return demoResponse(test);
  },

  saveTest: (input: CodingTestInput): Promise<CodingTest> => {
    test = {
      ...test,
      ...input,
      limitMinutes: Number(input.limitMinutes),
      linkDays: Number(input.linkDays),
    };
    return demoResponse(test);
  },

  recipients: (options?: RequestOptions): Promise<TestRecipient[]> => demoResponse(DEMO_RECIPIENTS, options),

  /** The demo sends no email. The argument is the candidate's ID. */
  sendTest: (candidateId: string): Promise<{ candidateId: string }> => demoResponse({ candidateId }),

  /** null when this candidate has not taken a coding test. */
  report: (candidateId: string, options?: RequestOptions): Promise<CodingReport | null> =>
    demoResponse(reports.find((item) => item.candidateId === candidateId) ?? null, options),

  addQuestion: ({ candidateId, problemId }: { candidateId: string; problemId: string }): Promise<CodingReport> => {
    const mark = (problem: SolvedProblem) =>
      problem.id === problemId ? { ...problem, isQuestionAdded: true } : problem;
    return updateReport(candidateId, (report) => ({ ...report, problems: report.problems.map(mark) }));
  },

  saveNote: ({ candidateId, note }: { candidateId: string; note: string }): Promise<CodingReport> =>
    updateReport(candidateId, (report) => ({ ...report, teamNote: note })),
};
