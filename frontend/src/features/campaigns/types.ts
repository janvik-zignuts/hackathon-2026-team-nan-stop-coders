// The API's own shapes (snake_case), so nothing is renamed on the way in or out.

import type { CandidateSource, CandidateType, Stage } from '@/lib/candidateStage';
import type { EmploymentType } from '@/lib/employmentType';

export const CAMPAIGN_STATUSES = ['draft', 'published', 'paused', 'closed'] as const;
export type CampaignStatus = (typeof CAMPAIGN_STATUSES)[number];
export type CampaignTemplate = 'campus' | 'lateral' | 'sales' | 'blank';

export type StepKind = 'test' | 'interview';
export type SkillNeed = 'required' | 'preferred';
export type ApprovalPart = 'skills' | 'rules' | 'steps';
export type Monitoring = 'screen' | 'screen_camera';
export type FirstStepAccess = 'open' | 'approval';
export type BackgroundJobStatus = 'queued' | 'running' | 'done' | 'failed';

export type RuleResult = 'met' | 'not_met' | 'unknown';

export type CampaignListItem = {
  id: string;
  /** Can be empty while a draft. */
  name: string;
  template: CampaignTemplate;
  jobs: { job_id: string; title: string }[];
  openings: number;
  opens_on: string | null;
  closes_on: string | null;
  status: CampaignStatus;
  setup_step: number;
  candidate_count: number;
  created_at: string;
};

export type TemplateStep = { kind: StepKind; minutes: number; weight: number; pass_mark: number };
export type Template = { code: CampaignTemplate; title: string; notes: string; steps: TemplateStep[] };

export type Step = TemplateStep & {
  id: string;
  /** Skills of this job that the step checks. */
  skill_ids: string[];
  position: number;
  monitoring: Monitoring;
  notice_version: number;
};
export type StepInput = TemplateStep & Pick<Step, 'skill_ids'>;

export type CampaignJob = {
  job_id: string;
  title: string;
  description: string;
  department: string;
  employment_type: EmploymentType | null;
  experience_min: number | null;
  experience_max: number | null;
  openings: number;
  status: 'active' | 'inactive';
  /** False: only `openings` and `status` of this job can change here. */
  can_edit: boolean;
  steps: Step[];
};

export type ScoreGuide = { low?: string; middle?: string; high?: string };

export type Skill = {
  id: string;
  name: string;
  need: SkillNeed;
  weight: number;
  reason: string;
  score_guide: ScoreGuide;
  position: number;
};

export type Approval = { part: ApprovalPart; approved_by: { id: string; name: string }; approved_at: string };

/** Whether AI has made the test and the interview of a job. */
export type Preparation = 'none' | 'working' | 'ready' | 'failed';

export type BackgroundJob = { id: string; status: BackgroundJobStatus; error_code: string };

export type JobSetup = {
  job_id: string;
  skills: Skill[];
  approvals: Approval[];
  /** Someone has started a step: skills, steps and questions are read only. */
  is_locked: boolean;
  suggestions_simulated: boolean;
  suggestion_job: BackgroundJob | null;
  preparation: Preparation;
};

export type Rules = {
  degrees: string[];
  year_from: number | null;
  year_to: number | null;
  min_marks: number | null;
  min_experience: number | null;
  locations: string[];
};

export type Setup = {
  setup_step: number;
  first_step_access: FirstStepAccess;
  jobs: JobSetup[];
  rules: Rules;
  rules_approval: Approval | null;
  monitoring: Monitoring | null;
  /** Teammates who rate candidates. */
  reviewers: { id: string; name: string }[];
  public_slug: string | null;
  public_url: string | null;
  has_applications: boolean;
  /** Sent back unchanged with the next save: the server refuses it when someone else saved first. */
  updated_at: string;
};

export type Campaign = {
  id: string;
  name: string;
  template: CampaignTemplate;
  description: string;
  jobs: CampaignJob[];
  openings: number;
  opens_on: string | null;
  closes_on: string | null;
  registration_enabled: boolean;
  status: CampaignStatus;
  created_at: string;
  rules_in_words: string[];
  /** null for people without `campaigns.update`. */
  setup: Setup | null;
};

/** A job of the organisation, as `GET /jobs` lists it. */
export type Opening = { id: string; title: string; openings: number; status: 'draft' | 'active' | 'closed' };

export type JobInput = {
  job_id?: string;
  title?: string;
  description?: string;
  department?: string;
  employment_type?: EmploymentType | null;
  experience_min?: number | null;
  experience_max?: number | null;
  openings: number;
  status?: 'active' | 'inactive';
};

/** Send only what changed, with `updated_at`. */
export type CampaignUpdate = {
  updated_at: string;
  name?: string;
  description?: string;
  jobs?: JobInput[];
  registration_enabled?: boolean;
  opens_on?: string | null;
  closes_on?: string | null;
  setup_step?: number;
  first_step_access?: FirstStepAccess;
};

export type SkillInput = { id?: string; name: string; need: SkillNeed; weight: number; score_guide?: ScoreGuide };

export type RulesInput = Rules & { updated_at: string };

export type QuestionType = 'choice' | 'written' | 'case' | 'code';

export type CodeContent = {
  starter: Record<string, string>;
  sample_tests: { input: string; output: string }[];
  hidden_tests: { input: string; output: string }[];
};

export type TestQuestion = {
  id: string;
  type: QuestionType;
  body: string;
  marks: number;
  options: string[];
  correct_option: number | null;
  expected_points: string[];
  /** null unless `code`. */
  code: CodeContent | null;
  skill_id: string;
  source: 'ai' | 'person' | 'bank';
  approved_at: string | null;
  position: number;
};

export type AskedBy = 'hr' | 'domain' | 'manager';

export type InterviewQuestion = {
  id: string;
  skill_id: string;
  asked_by: AskedBy;
  body: string;
  follow_up: string;
  expected_points: string[];
  position: number;
};

export type Questions = {
  job_id: string;
  test_questions: TestQuestion[];
  interview_questions: InterviewQuestion[];
  locked: boolean;
};

export type TestQuestionInput = {
  type: Exclude<QuestionType, 'code'>;
  body: string;
  marks: number;
  options?: string[];
  correct_option?: number;
  expected_points?: string[];
  skill_id: string;
};

export type InterviewQuestionInput = {
  skill_id: string;
  asked_by: AskedBy;
  body: string;
  follow_up?: string;
};

/** Send `correct_option` whenever `options` is sent. */
export type TestQuestionUpdate = Partial<Omit<TestQuestionInput, 'correct_option'>> & {
  correct_option?: number | null;
};

/** A question kept for other campaigns. */
export type SavedQuestion = {
  id: string;
  type: QuestionType;
  body: string;
  marks: number;
  options: string[];
  correct_option: number | null;
  expected_points: string[];
  /** The skill's name when it was saved. */
  skill: string;
};

export type Notice = { title: string; version: number; sections: { heading: string; items: string[] }[] };
export type CampaignNotice = { data_notice: Notice; steps: { step_id: string; kind: StepKind; notice: Notice }[] };
export type ReviewerOption = { id: string; name: string; roles: string[] };

/** A step of the setup that still has something to do. */
export type MissingItem = {
  step: 'job' | 'suggestions' | 'rounds' | 'questions' | 'review';
  job_id: string | null;
  text: string;
};

export type Progress = {
  applied: number;
  tested: number | null;
  interviewed: number | null;
  selected: number;
  on_hold: number;
  stages: Partial<Record<Stage, number>>;
  sources: Partial<Record<CandidateSource, number>>;
  jobs: { job_id: string; title: string; applied: number }[];
};

/** Every kind of round a result can be about. The setup offers only `StepKind`. */
export type RoundKind = StepKind | 'roleplay' | 'work_task' | 'external';

export type RoundResult = {
  kind: RoundKind;
  started: number;
  finished: number;
  /** 0 to 100. null when hidden, or when there is none. */
  average_score: number | null;
  /** null when hidden. */
  below_pass_mark: number | null;
};

/** `GET /analytics/campaigns/{id}`. People whose data was deleted are not counted. */
export type CampaignResults = {
  campaign_id: string;
  has_candidates: boolean;
  /** `invited`: reached a round. `completed`: finished every round they had to do. */
  funnel: Record<'applied' | 'invited' | 'started' | 'completed' | 'selected', number>;
  stages: Record<Stage, number>;
  /** Completed out of invited, in percent. null when nobody was invited. */
  completion_rate: number | null;
  steps: RoundResult[];
  /** True for people who cannot see all candidates: an average could give away one person's mark. */
  marks_hidden: boolean;
  /** Candidates with a complete score. null when hidden. */
  scored: number | null;
  average_score: number | null;
  /** Empty when marks are hidden. */
  score_ranges: { lowest: number; highest: number; candidates: number }[];
  /** True when only the newest 5,000 candidates are counted. */
  truncated: boolean;
};

export type ScoreSummary = {
  status: 'complete' | 'incomplete' | 'not_started';
  total: number | null;
  steps: { step_id: string; kind: StepKind; score: number | null; below_pass_mark: boolean }[];
  skills: { skill_id: string; name: string; score: number | null }[];
  below_pass_mark: string[];
};

export type NextAction = { code: string; text: string; who: 'team' | 'candidate' | 'nobody' };

export type ApplicationItem = {
  id: string;
  name: string;
  email: string;
  job: { job_id: string; title: string };
  applied_at: string;
  candidate_type: CandidateType;
  source: CandidateSource;
  stage: Stage;
  on_hold: boolean;
  version: number;
  rule_result: RuleResult;
  withdrawn: boolean;
  has_resume: boolean;
  resume_match_score: number | null;
  score: ScoreSummary | null;
  marks_hidden: boolean;
  warnings_to_check: number;
  next_action: NextAction;
};

export type StepResult = {
  step_id: string;
  kind: StepKind;
  minutes: number;
  weight: number;
  pass_mark: number;
  score: number | null;
  below_pass_mark: boolean;
  finished: boolean;
  /** Answers of the counted try without a mark. */
  answers_to_mark: number;
  left_out: boolean;
  left_out_reason: string | null;
  left_out_by: string | null;
  left_out_at: string | null;
};

export type SkillFinding = {
  skill_id: string;
  name: string;
  weight: number;
  score: number | null;
  group: 'strength' | 'worth_exploring' | null;
  /** No answer for this skill counts yet. */
  no_evidence: boolean;
  /** Exact words from an answer. */
  quote: string | null;
  question: string | null;
};

export type AttemptState = 'open' | 'dropped' | 'needs_team' | 'submitted';

export type AttemptInfo = {
  id: string;
  step_id: string;
  step_kind: StepKind;
  number: number;
  state: AttemptState;
  mode: 'voice' | 'text';
  started_at: string;
  deadline_at: string;
  submitted_at: string | null;
  submitted_by: 'candidate' | 'time' | 'team' | null;
  /** The latest finished try, used for the score. */
  counted: boolean;
};

export type HelpType = 'extra_time' | 'text_only' | 'fewer_checks' | 'human_interview' | 'no_agreement' | 'other';
export type HelpAction = 'approve' | 'talk' | 'arrange';

export type TeamRequest = {
  kind: 'help_request' | 'session_stopped' | 'new_time_requested' | 'missed_time' | 'deletion_request';
  /** The help request, attempt or deletion request to act on. null for the two about the interview time. */
  id: string | null;
  is_open: boolean;
  created_at: string;
  help_type?: HelpType | null;
  help_status?: 'waiting' | 'approved' | 'talking' | 'arranged' | null;
  note?: string;
  reply?: string;
  meeting_url?: string | null;
  step_kind?: StepKind | null;
};

export type ApplicationDetail = {
  id: string;
  campaign_id: string;
  campaign_name: string;
  campaign_status: CampaignStatus;
  job: { job_id: string; title: string };
  name: string;
  email: string;
  phone: string;
  degree: string;
  graduation_year: number | null;
  marks_percent: number | null;
  experience_years: number | null;
  location: string;
  candidate_type: CandidateType;
  source: CandidateSource;
  applied_at: string;
  /** null for an uploaded person who has not accepted it yet. */
  data_notice_accepted_at: string | null;
  /** Set when the personal data was removed. */
  withdrawn_at: string | null;
  stage: Stage;
  on_hold: boolean;
  version: number;
  rule: {
    result: RuleResult;
    reasons: { result: RuleResult; expected: string; actual: string }[];
    override_reason: string | null;
    override_by: string | null;
  };
  /** Approved help. null for interviewers. */
  support: { extra_time: boolean; text_only: boolean; camera_off: boolean } | null;
  next_action: NextAction;
  marks_hidden: boolean;
  score: ScoreSummary | null;
  steps: StepResult[];
  /** Empty when `marks_hidden`. */
  skills: SkillFinding[];
  /** Every try, oldest first. */
  attempts: AttemptInfo[];
  /** Open ones first. Empty for interviewers. */
  requests: TeamRequest[];
  second_tries: { step_id: string; step_kind: StepKind; offered_by: string | null; offered_at: string }[];
  warnings_to_check: number;
  window: { starts_at: string; ends_at: string; time_zone: string; missed: boolean } | null;
  allowed: {
    can_decide: boolean;
    can_rate: boolean;
    can_change_marks: boolean;
    can_update: boolean;
    can_complete_deletion: boolean;
    next_step: { id: string; kind: StepKind } | null;
  };
  previous_id: string | null;
  next_id: string | null;
};

export type DecisionOutcome = 'move_forward' | 'hold' | 'end_hold' | 'select' | 'reject';

/** Interview time. `time_zone` is an IANA name, shown to the candidate. */
export type TimeWindow = { starts_at: string; ends_at: string; time_zone: string };

export type DecisionInput = {
  outcome: DecisionOutcome;
  version: number;
  reason?: string;
  confirm?: boolean;
  window?: TimeWindow;
  /** Sent to the candidate instead of the standard text. */
  message?: string;
};

export type Decision = {
  id: string;
  outcome: DecisionOutcome;
  reason: string;
  from_stage: Stage;
  to_stage: Stage;
  /** The person's name. */
  decided_by: string | null;
  created_at: string;
};

export type AddResult = {
  added: number;
  skipped: number;
  skipped_rows: UploadRow[];
};

/** One checked row of a pasted or uploaded list. */
export type UploadRow = {
  /** From 1. */
  row: number;
  name: string;
  email: string;
  status: 'ready' | 'problem';
  problems: string[];
};
export type UploadCheck = { rows: UploadRow[]; ready: number; with_problems: number };

export type PersonRow = {
  name: string;
  email: string;
  phone: string;
  degree: string;
  year: string;
  marks: string;
  experience: string;
  location: string;
  source: CandidateSource;
};
/** Every value is text, as it stands in the file. The server reads and checks it. */
export type ImportRow = Partial<Omit<PersonRow, 'source'>> & { source?: string };

export type ResumeUploadResult = {
  files: {
    filename: string;
    status: 'saved' | 'no_match' | 'refused';
    reason: string;
    application_id: string | null;
  }[];
  saved: number;
  not_saved: number;
};

export type BoardColumn = { stage: Stage; total: number; items: ApplicationItem[] };
export type CampaignExport = { filename: string; content: string; rows: number; truncated: boolean };

export type BulkAction = 'move_forward' | 'hold' | 'reject';
export type BulkInput = {
  ids: string[];
  action: BulkAction;
  reason: string;
  confirm?: boolean;
  window?: TimeWindow;
};
export type BulkResult = {
  items: { application_id: string; ok: boolean; message: string; needs_confirmation?: boolean }[];
  succeeded: number;
  failed: number;
};

export type Resume = {
  filename: string;
  size: number;
  uploaded_at: string;
  match_status: 'waiting' | 'ready' | 'unreadable' | 'failed';
  match_score: number | null;
  items: { skill_id: string; skill_name: string; result: 'matched' | 'unclear' | 'missing'; quote: string }[];
  /** Skills changed after the match, so it should run again. */
  skills_changed: boolean;
  is_simulated: boolean;
  note?: string;
};

export type Mark = {
  id: string;
  /** null: a person must mark this answer. */
  score: number | null;
  marked_by: 'key' | 'tests' | 'ai' | 'person';
  is_ai_suggestion: boolean;
  reason: string;
  quote: string;
  first_score: number | null;
  first_marked_by: 'key' | 'tests' | 'ai' | 'person' | null;
  changed_by: string | null;
  changed_at: string | null;
};

export type TestAnswer = {
  question_id: string;
  type: QuestionType;
  skill_id: string;
  body: string;
  marks: number;
  options: string[];
  correct_option: number | null;
  expected_points: string[];
  answer: { option?: number | null; text?: string; language?: string; code?: string } | null;
  mark: Mark | null;
};

export type InterviewTurn = {
  id: string;
  asked_by: AskedBy;
  kind: 'question' | 'follow_up' | 'own_answer';
  body: string;
  expected_points: string[];
  /** Empty when skipped. */
  answer: string;
  answered_at: string | null;
  /** null for a follow-up: it is marked together with its question. */
  mark: Mark | null;
};

export type ApplicationAnswers = {
  marks_hidden: boolean;
  attempts: { attempt: AttemptInfo; test_answers: TestAnswer[]; turns: InterviewTurn[] }[];
};

export type WarningType =
  'left_screen' | 'other_window' | 'closed_full_screen' | 'copied' | 'pasted' | 'no_face' | 'many_faces';
export type WarningReview = 'concern' | 'no_problem' | 'not_sure';

export type Warning = {
  id: string;
  attempt_number: number;
  step_kind: StepKind;
  type: WarningType;
  happened_at: string;
  seconds: number | null;
  characters: number | null;
  place: string;
  /** The candidate's words. */
  explanation: string | null;
  review: WarningReview | null;
  review_note: string | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
};

export type Ratings = {
  marks_hidden: boolean;
  has_rated: boolean;
  can_rate: boolean;
  skills: { skill_id: string; name: string; ai_score: number | null; ai_level: number | null }[];
  people: {
    user_id: string;
    name: string | null;
    rated_at: string;
    ratings: { skill_id: string; value: number; note: string }[];
  }[];
};
export type RatingInput = { skill_id: string; value: number; note?: string };

export type ApplicationNote = {
  id: string;
  body: string;
  author_id: string;
  author: string | null;
  created_at: string;
};
export type HistoryItem = { id: string; label: string; actor: string; created_at: string };

export type InterviewWindow = TimeWindow & {
  state: 'upcoming' | 'open' | 'passed';
  /** The candidate's words when they asked for another time. */
  new_time_request: string | null;
};
export type WindowInput = TimeWindow & { notify: boolean; message?: string };

export type MessageTemplate =
  | 'application_received'
  | 'added_by_company'
  | 'new_link'
  | 'test_open'
  | 'interview_invite'
  | 'new_time'
  | 'second_try'
  | 'help_reply'
  | 'campaign_open_again'
  | 'selected'
  | 'not_selected'
  | 'data_deleted';
export const MESSAGE_STATUSES = ['queued', 'sent', 'failed', 'simulated'] as const;
export type MessageStatus = (typeof MESSAGE_STATUSES)[number];
export type MessagePreviewInput = { template: MessageTemplate } & Partial<TimeWindow>;

export type Message = {
  id: string;
  application_id: string;
  campaign_id: string;
  candidate_name: string;
  template: MessageTemplate;
  to_email: string;
  subject: string;
  body: string;
  status: MessageStatus;
  created_at: string;
  sent_at: string | null;
};

export type HelpReply = { action: HelpAction; reply?: string; meeting_url?: string };

export type DeletionStatus = 'asked' | 'done';
export type DeletionRequest = {
  id: string;
  application_id: string;
  campaign_id: string;
  campaign_name: string;
  job_title: string;
  /** null once the data is deleted. */
  name: string | null;
  email: string | null;
  status: DeletionStatus;
  created_at: string;
  done_at: string | null;
};

export type HomeAction = {
  application_id: string;
  campaign_id: string;
  campaign_name: string;
  job_title: string;
  name: string;
  stage: Stage;
  on_hold: boolean;
  applied_at: string;
  next_action: NextAction;
};
