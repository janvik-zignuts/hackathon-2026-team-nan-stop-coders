export const QUESTION_TYPES = ['choice', 'written', 'case', 'code'] as const;
export const INTERVIEWER_ROLES = ['hr', 'domain', 'manager', 'technical', 'culture'] as const;
export const DIFFICULTIES = ['easy', 'medium', 'hard'] as const;
export const CODE_LANGUAGES = ['python', 'javascript', 'java'] as const;

export type QuestionType = (typeof QUESTION_TYPES)[number];
export type InterviewerRole = (typeof INTERVIEWER_ROLES)[number];
export type Difficulty = (typeof DIFFICULTIES)[number];
export type CodeLanguage = (typeof CODE_LANGUAGES)[number];
/** `ai`: suggested, `person`: written here, `bank`: a saved question. */
export type QuestionSource = 'ai' | 'person' | 'bank';

export type CodeTest = { input: string; output: string };

export type CodeContent = {
  /** Only the languages the candidate may use. */
  starter: Partial<Record<CodeLanguage, string>>;
  sample_tests: CodeTest[];
  hidden_tests: CodeTest[];
};

export type QuestionContent = {
  type: QuestionType;
  body: string;
  marks: number;
  /** Empty unless `choice`. */
  options: string[];
  /** Index from 0. */
  correct_option: number | null;
  expected_points: string[];
  /** Null unless `code`. */
  code: CodeContent | null;
};

export type TestQuestion = QuestionContent & {
  id: string;
  /** The round it belongs to. */
  step_id: string | null;
  skill_id: string;
  source: QuestionSource;
  /** Null while it is a draft. */
  approved_at: string | null;
  position: number;
};

export type InterviewQuestion = {
  id: string;
  /** The round it belongs to. */
  step_id: string | null;
  skill_id: string;
  asked_by: InterviewerRole;
  body: string;
  follow_up: string;
  expected_points: string[];
  difficulty: Difficulty;
  /** In a voice call no follow-up is asked after this time. Null: the standard time. */
  answer_seconds: number | null;
  source: QuestionSource;
  position: number;
};

export type Questions = {
  job_id: string;
  test_questions: TestQuestion[];
  interview_questions: InterviewQuestion[];
  /** Read only: someone has applied or was invited, or the campaign is closed. */
  locked: boolean;
  campaign_updated_at: string;
};

/** The campaign's new `updated_at`, which the next save of its setup must send back. */
export type CampaignVersion = { campaign_updated_at: string };
export type TestQuestionChanged = CampaignVersion & { question: TestQuestion };
export type TestQuestionsChanged = CampaignVersion & { test_questions: TestQuestion[] };
export type ApprovedQuestions = CampaignVersion & { approved_ids: string[] };
export type InterviewQuestionChanged = CampaignVersion & { question: InterviewQuestion };

/** Fields that do not belong to the type are left out. */
export type TestQuestionBody = Pick<QuestionContent, 'type' | 'body' | 'marks'> & {
  skill_id: string;
  options?: string[];
  correct_option?: number;
  expected_points?: string[];
  code?: CodeContent;
};

export type InterviewQuestionBody = Pick<
  InterviewQuestion,
  'skill_id' | 'asked_by' | 'body' | 'follow_up' | 'expected_points' | 'difficulty' | 'answer_seconds'
>;

/** The round of a new question. A position can have two rounds of the same kind. */
export type InRound = { step_id?: string };

export type FromSavedBody = InRound & { ids: string[]; skill_id?: string };

export type SavedQuestion = QuestionContent & {
  id: string;
  /** The skill's name when it was saved. */
  skill: string;
};

export type JobSkill = { id: string; name: string };

/** A round with questions. The other kinds of rounds have none. */
export type QuestionRound = {
  id: string;
  kind: string;
  name: string;
  minutes: number;
  approved_at: string | null;
};

/** The parts of `GET /campaigns/{id}` that the questions need. */
export type CampaignForQuestions = {
  status: 'draft' | 'published' | 'paused' | 'closed';
  jobs: { job_id: string; status: 'active' | 'inactive'; steps: QuestionRound[] }[];
  /** Null for people without `campaigns.update`. */
  setup: {
    jobs: { job_id: string; skills: JobSkill[]; suggestions_simulated: boolean; finalised_at: string | null }[];
    updated_at: string;
  } | null;
};
