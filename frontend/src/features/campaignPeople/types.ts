export const STAGES = ['applied', 'test', 'interview', 'selected', 'rejected'] as const;
export type Stage = (typeof STAGES)[number];

export const SOURCES = [
  'HR_MANUAL',
  'PUBLIC_LINK',
  'CSV_IMPORT',
  'REFERRAL',
  'LINKEDIN',
  'JOB_PORTAL',
  'ATS_IMPORT',
  'OTHER',
] as const;
export type Source = (typeof SOURCES)[number];

/** For a person: how they were first added. For an application: how it was made. */
export const PERSON_TYPES = ['NORMAL', 'CAMPAIGN'] as const;
export type PersonType = (typeof PERSON_TYPES)[number];

/** Whether the person fits "who can apply". */
export const RULE_RESULTS = ['met', 'not_met', 'unknown'] as const;
export type RuleResult = (typeof RULE_RESULTS)[number];

export type StepKind = 'test' | 'interview';

/** A position of the campaign, given by the page. */
export type CampaignJobOption = { id: string; title: string; status: 'active' | 'inactive' };

export type StepScore = {
  step_id: string;
  kind: StepKind;
  /** 0 to 100. `null` while the step is not finished or needs a mark. */
  score: number | null;
  below_pass_mark: boolean;
};

export type ScoreSummary = {
  status: 'complete' | 'incomplete' | 'not_started';
  /** 0 to 100, only when `status` is `complete`. */
  total: number | null;
  steps: StepScore[];
  skills: { skill_id: string; name: string; score: number | null }[];
  below_pass_mark: string[];
};

export type NextAction = {
  code:
    | 'answer_request'
    | 'session_stopped'
    | 'new_time_requested'
    | 'missed_time'
    | 'set_interview_time'
    | 'review_application'
    | 'add_ratings'
    | 'check_warnings'
    | 'mark_answers'
    | 'next_step'
    | 'final_decision'
    | 'second_try_open'
    | 'step_running'
    | 'step_waiting'
    | 'decided'
    | 'withdrawn';
  /** Ready to show, such as "Check 2 warnings". */
  text: string;
  who: 'team' | 'candidate' | 'nobody';
};

/** One row of `GET /campaigns/{id}/applications`, and one card of the board. */
export type CampaignPerson = {
  id: string;
  name: string;
  email: string;
  job: { job_id: string; title: string };
  /** ISO time */
  applied_at: string;
  type: PersonType;
  source: Source;
  candidate_type: PersonType;
  candidate_source: Source;
  stage: Stage;
  on_hold: boolean;
  version: number;
  rule_result: RuleResult;
  /** Personal data was removed on request. */
  withdrawn: boolean;
  has_resume: boolean;
  /** 0 to 100, not part of the score. Always `null` for interviewers. */
  resume_match_score: number | null;
  /** `null` when `marks_hidden` is true. */
  score: ScoreSummary | null;
  /** An interviewer who has not rated this person yet. */
  marks_hidden: boolean;
  warnings_to_check: number;
  next_action: NextAction;
};

export type PeoplePage = { items: CampaignPerson[]; total: number; page: number; page_size: number };

export type PeopleQuery = {
  search?: string;
  stage?: Stage | null;
  on_hold?: boolean | null;
  rule_result?: RuleResult | null;
  job_id?: string;
  source?: Source | null;
  candidate_type?: PersonType | null;
  candidate_source?: Source | null;
  needs_action?: boolean | null;
  include_withdrawn?: boolean;
  sort: 'newest' | 'score';
  page: number;
  page_size: number;
};

export type BoardQuery = { search?: string; job_id?: string };

/** `items` are the newest, 200 at most. `total` counts everyone in the stage. */
export type BoardColumn = { stage: Stage; total: number; items: CampaignPerson[] };
export type Board = { columns: BoardColumn[] };

export type BulkAction = 'move_forward' | 'hold' | 'reject';

export type BulkDecisionInput = {
  ids: string[];
  action: BulkAction;
  reason: string;
  confirm?: boolean;
  /** Only when the next step is the interview. Times are ISO with a timezone. */
  window?: { starts_at: string; ends_at: string; time_zone: string };
};

export type BulkItemResult = {
  application_id: string;
  ok: boolean;
  /** Ready to show beside the person. */
  message: string;
  /** Send this person again with `confirm: true`. */
  needs_confirmation: boolean;
  stage: Stage | null;
  version: number | null;
};

export type BulkDecisionResult = { items: BulkItemResult[]; succeeded: number; failed: number };

/** One person to add. Every value is text, and empty when it is missing. */
export type UploadRow = {
  name: string;
  email: string;
  phone: string;
  degree: string;
  year: string;
  marks: string;
  experience: string;
  location: string;
  source: string;
};

export type UploadInput = { job_id: string; rows: UploadRow[] };

export type CheckedUploadRow = {
  /** Position in the list, from 1. */
  row: number;
  name: string;
  email: string;
  status: 'ready' | 'problem';
  /** Ready to show, such as "The name is missing". */
  problems: string[];
};

export type UploadCheck = { rows: CheckedUploadRow[]; ready: number; with_problems: number };
export type UploadResult = { added: number; skipped: number; skipped_rows: CheckedUploadRow[] };

export type ResumeFileResult = {
  filename: string;
  /** `no_match`: nobody in this campaign has this email. */
  status: 'saved' | 'no_match' | 'refused';
  /** Ready to show. Empty when saved. */
  reason: string;
  application_id: string | null;
};

export type ResumeUploadResult = { files: ResumeFileResult[]; saved: number; not_saved: number };

/** The result of many files, which go in several requests. */
export type ResumeBatchResult = {
  files: ResumeFileResult[];
  /** Files after a failed request. They can be sent again. */
  unsent: File[];
  /** Why the sending stopped. Empty when everything was sent. */
  problem: string;
};

export type CampaignExport = { filename: string; content: string; rows: number; truncated: boolean };

export type StepAnalytics = {
  kind: StepKind;
  started: number;
  finished: number;
  /** `null` when hidden or when there is none. */
  average_score: number | null;
  below_pass_mark: number | null;
};

/** `GET /analytics/campaigns/{id}` */
export type CampaignResults = {
  campaign_id: string;
  has_candidates: boolean;
  funnel: { applied: number; invited: number; started: number; completed: number; selected: number };
  stages: Record<Stage, number>;
  /** Percent of the invited people. `null` when nobody was invited. */
  completion_rate: number | null;
  steps: StepAnalytics[];
  marks_hidden: boolean;
  /** People with a complete score. */
  scored: number | null;
  average_score: number | null;
  score_ranges: { lowest: number; highest: number; candidates: number }[];
  /** Only the newest 5,000 people are included. */
  truncated: boolean;
};

export type ResultsQuery = { from?: string; to?: string; job_id?: string };
