export const PROBLEM_LEVELS = ['easy', 'medium', 'hard'] as const;

export type ProblemLevel = (typeof PROBLEM_LEVELS)[number];

export type ProblemSummary = {
  id: string;
  name: string;
  topic: string;
  level: ProblemLevel;
  /** Expected time. */
  minutes: number;
  checkCount: number;
};

export type ProblemCheck = {
  input: string;
  expected: string;
  /** Candidates see it as an example. Hidden checks run only when they submit. */
  isVisible: boolean;
};

export type CodingProblem = Omit<ProblemSummary, 'checkCount'> & {
  /** What the candidate reads. */
  statement: string;
  /** What each check's input holds, such as "Orders". */
  inputName: string;
  inputHint: string;
  modelAnswer: string;
  checks: ProblemCheck[];
  usedInTests: number;
};

export type CodingTest = {
  jobTitle: string;
  name: string;
  limitMinutes: number;
  /** How long a candidate's link works. */
  linkDays: number;
  /** In the order candidates get them. */
  problemIds: string[];
  languages: string[];
  allowsExtraTime: boolean;
  allowsHints: boolean;
};

export type TestRecipient = { id: string; name: string; link: string };

type FailedCheck = { checkNumber: number; input: string; answer: string; expected: string };

export type SolvedProblem = {
  id: string;
  name: string;
  minutes: number;
  runs: number;
  checkCount: number;
  passedCount: number;
  statement: string;
  code: string;
  /** What the AI noticed. `lines` start at 1. */
  notes: { title: string; text: string; lines: number[] }[];
  suggestedQuestion: string;
  isQuestionAdded: boolean;
  inputName: string;
  failedChecks: FailedCheck[];
};

export type CodingReport = {
  candidateId: string;
  name: string;
  testName: string;
  /** ISO date */
  takenAt: string;
  minutesUsed: number;
  limitMinutes: number;
  language: string;
  headline: string;
  summary: string;
  problems: SolvedProblem[];
  teamNote: string;
  /** Everyone who took this test, best first. */
  results: { candidateId: string; name: string; passedCount: number; checkCount: number }[];
};
