export const REPORT_ROUNDS = ['interview', 'practical', 'discussion'] as const;
export type ReportRound = (typeof REPORT_ROUNDS)[number];

export const roundNames: Record<ReportRound, string> = {
  interview: 'Interview',
  practical: 'Practical task',
  discussion: 'Group discussion',
};

/** What a person can decide. Each one is also the status the candidate moves to. */
export const DECISIONS = ['shortlisted', 'on_hold', 'rejected'] as const;
export type Decision = (typeof DECISIONS)[number];

export type Report = {
  candidateId: string;
  name: string;
  jobTitle: string;
  /** ISO time */
  finishedAt: string;
  minutes: number;
  headline: string;
  /** What to ask or check next. */
  advice: string;
  /** Scores are out of 100 and the weights add up to 100. */
  rounds: { code: ReportRound; score: number; weight: number }[];
  /** Scores are out of 5. */
  interviewPoints: { name: string; score: number; reason: string; quote: string }[];
  discussionPoints: { name: string; score: number }[];
  /** One sentence for each hint the candidate asked for. */
  hints: string[];
  /** Things that happened during the interview and that a person should look at. */
  reviewNotes: string[];
  strengths: string;
  gaps: string;
  hasTranscript: boolean;
  hasCodingTest: boolean;
  decision: { value: Decision; note: string } | null;
};

export type TranscriptTurn = {
  id: string;
  round: ReportRound;
  /** Seconds from the start of the recording. */
  at: number;
  speaker: { role: 'hr' | 'expert' | 'management' | 'person' | 'system'; name: string };
  text: string;
  tag?: { kind: 'score' | 'hint' | 'review' | 'info'; label: string };
};

export type Transcript = {
  candidateId: string;
  name: string;
  jobTitle: string;
  finishedAt: string;
  /** Length of the recording in seconds. */
  duration: number;
  turns: TranscriptTurn[];
};

export type Comparison = {
  jobTitle: string;
  people: { candidateId: string; name: string; score: number; summary: string }[];
  /** `scores` is keyed by candidate ID. */
  points: { name: string; weight?: number; outOf: number; scores: Record<string, number>; reason: string }[];
};
