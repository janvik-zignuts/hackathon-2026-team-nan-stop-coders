export type FormField = 'degree' | 'graduation_year' | 'marks_percent' | 'experience_years' | 'location';
export type StepKind = 'test' | 'interview';
export type Notice = { title: string; version: number; sections: { heading: string; items: string[] }[] };

export type PublicJob = {
  job_id: string;
  title: string;
  description: string;
  department: string;
  employment_type: 'full_time' | 'part_time' | 'contract' | 'internship' | null;
  experience_min: number | null;
  experience_max: number | null;
  openings: number;
  steps: { kind: StepKind; minutes: number }[];
  data_notice: Notice;
};

export type PublicCampaign = {
  state: 'open' | 'not_open' | 'paused' | 'closed';
  name: string;
  organisation_name: string;
  opens_on: string | null;
  closes_on: string | null;
  time_zone: string;
  details: { description: string; jobs: PublicJob[]; fields: FormField[] } | null;
};

export type ApplyResult = { status: 'created' | 'check_email'; resume_saved: boolean | null };

export type NextStepCode =
  | 'application_received'
  | 'test_open'
  | 'test_in_progress'
  | 'interview_not_open'
  | 'interview_open'
  | 'interview_in_progress'
  | 'interview_time_passed'
  | 'interview_stopped'
  | 'campaign_paused'
  | 'campaign_closed'
  | 'human_interview'
  | 'nothing_to_do'
  | 'selected'
  | 'rejected';

export const HELP_TYPES = [
  'extra_time',
  'text_only',
  'fewer_checks',
  'human_interview',
  'no_agreement',
  'other',
] as const;
export type HelpType = (typeof HELP_TYPES)[number];

export type CandidatePage = {
  organisation_name: string;
  job_name: string;
  campaign_name: string;
  first_name: string;
  must_accept_data_notice: boolean;
  data_notice: Notice | null;
  next_step: {
    code: NextStepCode;
    heading: string;
    text: string;
    button: string | null;
    /** The step the button opens. */
    step_id: string | null;
    /** The started attempt to continue. */
    attempt_id: string | null;
    opens_at: string | null;
    closes_at: string | null;
    /** Show the interview time in this time zone. */
    time_zone: string | null;
    meeting_url: string | null;
    can_ask_for_time: boolean;
    time_requested: boolean;
  };
  progress: { step_id: string; kind: StepKind; minutes: number; state: 'waiting' | 'open' | 'in_progress' | 'done' }[];
  /** The latest request that still waits for an answer. */
  help_request: { id: string; type: HelpType; note: string; created_at: string } | null;
  deletion_requested: boolean;
};

export type Monitoring = 'screen' | 'screen_camera';
export type AttemptMode = 'voice' | 'text';
/** `dropped`: paused until the next contact. `needs_team`: the company decides what happens. */
export type AttemptState = 'open' | 'dropped' | 'needs_team' | 'submitted';

export type StepNotice = {
  step_id: string;
  kind: StepKind;
  version: number;
  monitoring: Monitoring;
  notice: Notice;
  accepted: boolean;
};

export type AttemptSummary = {
  id: string;
  step_id: string;
  kind: StepKind;
  number: number;
  state: AttemptState;
  mode: AttemptMode;
  monitoring: Monitoring;
  started_at: string;
  deadline_at: string;
  /** The difference with this computer's clock goes into the countdown. */
  server_now: string;
  submitted_at: string | null;
};

export const CODE_LANGUAGES = ['python', 'javascript', 'java', 'cpp'] as const;
export type CodeLanguage = (typeof CODE_LANGUAGES)[number];

export type TestQuestion = {
  id: string;
  type: 'choice' | 'written' | 'case' | 'code';
  body: string;
  marks: number;
  options: string[];
  starter: Partial<Record<CodeLanguage, string>>;
  sample_tests: { input: string; output: string }[];
};

export type AnswerValue = { option: number | null } | { text: string } | { language: CodeLanguage; code: string };

/** The questions and answers are there only while a test is running. */
export type Attempt = AttemptSummary & {
  questions: TestQuestion[];
  answers: { question_id: string; value: AnswerValue; saved_at: string }[];
};

export type RunResult = {
  id: string;
  /** The code runs in the background: load it again while it is `running`. */
  status: 'running' | 'done' | 'failed';
  message: string;
  /** Only for Java. Then there are no results. */
  compile_error: string;
  results: {
    input: string;
    /** Null for the candidate's own input. */
    expected: string | null;
    output: string;
    error: string;
    status: 'passed' | 'wrong_output' | 'too_slow' | 'crashed' | 'finished';
    passed: boolean;
  }[];
};

export type WarningType =
  'left_screen' | 'other_window' | 'closed_full_screen' | 'copied' | 'pasted' | 'no_face' | 'many_faces';

export type WarningInput = {
  /** Made in the browser. The server saves the same one only once. */
  client_id: string;
  type: WarningType;
  happened_at: string;
  seconds?: number;
  /** How many characters. The text itself is never sent. */
  characters?: number;
  place?: string;
};

export type OwnWarnings = {
  items: {
    id: string;
    type: WarningType;
    happened_at: string;
    seconds: number | null;
    characters: number | null;
    place: string;
    explanation: string | null;
  }[];
  /** True after the explanations were sent or skipped. */
  warnings_explained: boolean;
};

export type SubmitResult = { state: AttemptState; submitted_at: string; warnings_to_explain: number };
export type Contact = { state: AttemptState; server_now: string; deadline_at: string };

export type InterviewerRole = 'hr' | 'domain' | 'manager';
export type TurnQuestion = {
  id: string;
  asked_by: InterviewerRole;
  kind: 'question' | 'follow_up' | 'own_answer';
  body: string;
};
export type InterviewProgress = { now: number; about: number };

export type Interview = {
  state: AttemptState;
  mode: AttemptMode;
  server_now: string;
  deadline_at: string;
  turns: (TurnQuestion & { answer: string; answered: boolean })[];
  /** null when the interview is over. */
  current: TurnQuestion | null;
  progress: InterviewProgress;
};
export type TurnAnswerResult = { state: AttemptState; next: TurnQuestion | null; progress: InterviewProgress };
