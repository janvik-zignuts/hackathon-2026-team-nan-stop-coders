import { notConnected } from '@/lib/api/notConnected';

import type { CodingTestInput, ProblemInput } from '../schema';
import type { CodingProblem, CodingReport, CodingTest, ProblemSummary, TestRecipient } from '../types';

type RequestOptions = { signal?: AbortSignal };

type RunChecksVariables = {
  /** Missing while the problem is new. */
  problemId?: string;
  inputName: string;
  modelAnswer: string;
  checks: { input: string; expected: string }[];
};
type SaveProblemVariables = { id?: string; input: ProblemInput };

type CodingTestsService = {
  problems: (options?: RequestOptions) => Promise<ProblemSummary[]>;
  problem: (id: string, options?: RequestOptions) => Promise<CodingProblem>;
  /** One message for each check, or null when the model answer matches. */
  runChecks: (variables: RunChecksVariables) => Promise<(string | null)[]>;
  saveProblem: (variables: SaveProblemVariables) => Promise<ProblemSummary>;
  test: (options?: RequestOptions) => Promise<CodingTest>;
  setTestProblems: (problemIds: string[]) => Promise<CodingTest>;
  saveTest: (input: CodingTestInput) => Promise<CodingTest>;
  recipients: (options?: RequestOptions) => Promise<TestRecipient[]>;
  /** The argument is the candidate's ID. */
  sendTest: (candidateId: string) => Promise<{ candidateId: string }>;
  /** null when this candidate has not taken a coding test. */
  report: (candidateId: string, options?: RequestOptions) => Promise<CodingReport | null>;
  addQuestion: (variables: { candidateId: string; problemId: string }) => Promise<CodingReport>;
  saveNote: (variables: { candidateId: string; note: string }) => Promise<CodingReport>;
};

// The backend has no endpoints for this yet.
export const codingTestsService: CodingTestsService = {
  problems: notConnected,
  problem: notConnected,
  runChecks: notConnected,
  saveProblem: notConnected,
  test: notConnected,
  setTestProblems: notConnected,
  saveTest: notConnected,
  recipients: notConnected,
  sendTest: notConnected,
  report: notConnected,
  addQuestion: notConnected,
  saveNote: notConnected,
};
