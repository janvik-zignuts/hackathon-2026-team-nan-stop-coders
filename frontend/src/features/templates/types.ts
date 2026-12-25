export const INTERVIEWERS = ['hr', 'field', 'management'] as const;

/** The AI interviewer who asks a question. */
export type Interviewer = (typeof INTERVIEWERS)[number];

export type Round = {
  id: string;
  name: string;
  description: string;
  minutes: number;
  /** Percent of the final score. All rounds together make 100. */
  weight: number;
  /** Added by the team, so it can be removed again. */
  isCustom: boolean;
  /** This round can hold coding problems. */
  hasCodingTest: boolean;
};

export type Question = {
  id: string;
  text: string;
  interviewer: Interviewer;
  skill: string;
  minutes: number;
  /** The AI scores against this. */
  goodAnswer: string;
  hint: string;
};

export type InterviewTemplate = {
  id: string;
  jobTitle: string;
  rounds: Round[];
  questions: Question[];
};

export type StarterTemplate = {
  id: string;
  name: string;
  description: string;
  field: 'it' | 'marketing';
};
