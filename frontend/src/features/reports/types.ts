export type Stage = 'applied' | 'test' | 'interview' | 'selected' | 'rejected';
export type StepKind = 'test' | 'interview';
export type InterviewerRole = 'hr' | 'domain' | 'manager' | 'technical' | 'culture';

/** Work that the server does later. `done` and `failed` are final. */
export type BackgroundJob = { id: string; status: 'queued' | 'running' | 'done' | 'failed'; created_at: string };
export type CampaignStatus = 'draft' | 'published' | 'paused' | 'closed';

export type ActionCode =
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

export type RuleName = 'degree' | 'graduation_year' | 'marks' | 'experience' | 'location';
export type RuleReason = { rule: RuleName; result: 'not_met' | 'unknown'; expected: string; actual: string };

export type StepResult = {
  step_id: string;
  kind: StepKind;
  minutes: number;
  /** Share of the overall score in percent. */
  weight: number;
  pass_mark: number;
  /** null when hidden, not finished or not marked. */
  score: number | null;
  below_pass_mark: boolean;
  finished: boolean;
  answers_to_mark: number;
  /** Questions that everyone must get and this person did not. Above 0 there is no score: it is not a zero. */
  not_asked: number;
  /** This step does not count. */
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
  attempt_id: string | null;
  question_id: string | null;
  turn_id: string | null;
  question: string | null;
};

export type Attempt = {
  id: string;
  step_id: string;
  step_kind: StepKind;
  /** 1 for the first try. */
  number: number;
  state: 'open' | 'dropped' | 'needs_team' | 'submitted';
  mode: 'voice' | 'text';
  started_at: string;
  deadline_at: string;
  submitted_at: string | null;
  submitted_by: 'candidate' | 'time' | 'team' | null;
  /** The latest finished try, used for the score. */
  counted: boolean;
};

export type HelpType = 'extra_time' | 'text_only' | 'fewer_checks' | 'human_interview' | 'no_agreement' | 'other';
export type HelpStatus = 'waiting' | 'approved' | 'talking' | 'arranged';

export type TeamRequest = {
  kind: 'help_request' | 'session_stopped' | 'new_time_requested' | 'missed_time' | 'deletion_request';
  /** The help request, attempt or deletion request. null for the two about the interview time. */
  id: string | null;
  is_open: boolean;
  created_at: string;
  help_type: HelpType | null;
  help_status: HelpStatus | null;
  /** The candidate's words. */
  note: string;
  /** The team's answer. */
  reply: string;
  meeting_url: string | null;
  step_kind: StepKind | null;
};

type SkillRef = { skill_id: string; name: string };

/** What AI recommends. It never changes the stage: a person decides. */
export type Recommendation = {
  label: 'recommend_advance' | 'review_further' | 'not_recommended';
  /** Ready to show. */
  label_text: string;
  confidence: 'low' | 'medium' | 'high';
  /** Can be empty. */
  summary: string;
  /** Each comes from one answer: a test question or an interview question. */
  reasons: { text: string; attempt_id: string; question_id: string | null; turn_id: string | null }[];
  skills_not_covered: SkillRef[];
  /** Always shown next to the label. */
  note: string;
  /** A mark or a step changed since. */
  is_outdated: boolean;
  /** Made from the scores, without AI. */
  is_simulated: boolean;
  created_at: string;
};

/** `GET /applications/{id}`. For people from a campaign, and for others once an AI interview is set up. */
export type Report = {
  id: string;
  /** `NORMAL`: added without a campaign. Then nobody can open the campaign fields below. */
  type: 'NORMAL' | 'CAMPAIGN';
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
  applied_at: string;
  /** Personal data was removed. */
  withdrawn_at: string | null;
  stage: Stage;
  on_hold: boolean;
  /** Sent back with a decision. */
  version: number;
  rule: {
    result: 'met' | 'not_met' | 'unknown';
    reasons: RuleReason[];
    /** Why a person accepted them anyway. */
    override_reason: string | null;
    override_by: string | null;
  };
  /** Approved help. null for interviewers. */
  support: { extra_time: boolean; text_only: boolean; camera_off: boolean } | null;
  next_action: { code: ActionCode; text: string; who: 'team' | 'candidate' | 'nobody' };
  /** An interviewer who has not rated yet sees no marks. */
  marks_hidden: boolean;
  score: { status: 'complete' | 'incomplete' | 'not_started'; total: number | null } | null;
  steps: StepResult[];
  /** Empty while marks are hidden. */
  skills: SkillFinding[];
  /** null when there is none, or while marks are hidden. */
  recommendation: Recommendation | null;
  /** The latest request to AI. Always null for interviewers. */
  recommendation_job: BackgroundJob | null;
  warnings_to_check: number;
  /** When a teammate marked the report as read. Not a decision. */
  reviewed_at: string | null;
  reviewed_by: string | null;
  attempts: Attempt[];
  /** Open ones first. Empty for interviewers. */
  requests: TeamRequest[];
  window: { starts_at: string; ends_at: string; time_zone: string; missed: boolean } | null;
  /** Offered and not used yet. */
  second_tries: { step_id: string; step_kind: StepKind; offered_by: string | null; offered_at: string }[];
  allowed: {
    can_decide: boolean;
    can_rate: boolean;
    can_change_marks: boolean;
    can_update: boolean;
    can_complete_deletion: boolean;
    /** What moving forward opens. null when no step is left. */
    next_step: { id: string; kind: StepKind } | null;
  };
  /** The next newer candidate. */
  previous_id: string | null;
  /** The next older candidate. */
  next_id: string | null;
};

export type MarkedBy = 'key' | 'tests' | 'ai' | 'person';

export type Mark = {
  id: string;
  /** null: a person must mark this answer. */
  score: number | null;
  marked_by: MarkedBy;
  is_ai_suggestion: boolean;
  reason: string;
  quote: string;
  /** Expected points that the answer covers or misses. null when AI did not check them. */
  covered_points: string[] | null;
  missed_points: string[] | null;
  /** The value before a person changed it. */
  first_score: number | null;
  first_marked_by: MarkedBy | null;
  changed_by: string | null;
  changed_at: string | null;
};

export type TestAnswer = {
  question_id: string;
  type: 'choice' | 'written' | 'case' | 'code';
  skill_id: string;
  body: string;
  marks: number;
  options: string[];
  /** Position in `options`. null while marks are hidden. */
  correct_option: number | null;
  expected_points: string[];
  answer: { option?: number; text?: string; language?: string; code?: string } | null;
  saved_at: string | null;
  /** null when hidden or not finished. */
  mark: Mark | null;
};

export type InterviewTurn = {
  id: string;
  position: number;
  asked_by: InterviewerRole;
  /** Where the question came from, ready to show, such as "Resume". */
  source_text: string;
  kind: 'question' | 'follow_up' | 'own_answer';
  /** For a follow-up: the question it belongs to. It is marked together with that one. */
  parent_id: string | null;
  test_question_id: string | null;
  skill_id: string;
  body: string;
  expected_points: string[];
  /** Empty when skipped. */
  answer: string;
  asked_at: string;
  answered_at: string | null;
  mark: Mark | null;
};

export type AttemptAnswers = {
  attempt: Attempt;
  test_answers: TestAnswer[];
  turns: InterviewTurn[];
  /** Skills of the interview without an answer. */
  skills_not_reached: SkillRef[];
  /** Must-ask questions of an ended interview that were never asked. */
  not_asked: { question_id: string; skill_id: string; asked_by: InterviewerRole; body: string }[];
};

/** `GET /applications/{id}/answers`. */
export type Answers = { marks_hidden: boolean; attempts: AttemptAnswers[] };

export type WarningType =
  'left_screen' | 'other_window' | 'closed_full_screen' | 'copied' | 'pasted' | 'no_face' | 'many_faces';
export const WARNING_REVIEWS = ['no_problem', 'not_sure', 'concern'] as const;
export type WarningReview = (typeof WARNING_REVIEWS)[number];

export type SessionWarning = {
  id: string;
  attempt_id: string;
  attempt_number: number;
  step_kind: StepKind;
  type: WarningType;
  happened_at: string;
  seconds: number | null;
  characters: number | null;
  /** Such as "Question 3". */
  place: string;
  /** The candidate's words. */
  explanation: string | null;
  review: WarningReview | null;
  review_note: string | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
};

export type WarningList = { items: SessionWarning[]; to_check: number };

export type SkillRating = { skill_id: string; value: number; note: string };

/** `GET /applications/{id}/ratings`. */
export type Ratings = {
  marks_hidden: boolean;
  has_rated: boolean;
  can_rate: boolean;
  skills: { skill_id: string; name: string; ai_score: number | null; ai_level: number | null }[];
  people: { user_id: string; name: string | null; rated_at: string; ratings: SkillRating[] }[];
};

export type Note = { id: string; body: string; author_id: string; author: string | null; created_at: string };

export const OUTCOMES = ['move_forward', 'hold', 'end_hold', 'select', 'reject'] as const;
export type Outcome = (typeof OUTCOMES)[number];

export type Decision = {
  id: string;
  outcome: Outcome;
  reason: string;
  from_stage: Stage;
  to_stage: Stage;
  unchecked_warnings: number;
  decided_by: string | null;
  created_at: string;
};

export type HistoryItem = {
  id: string;
  action: string;
  /** Ready to show, such as "Answers opened". */
  label: string;
  /** A name, or `system` or `candidate`. */
  actor: string;
  created_at: string;
};

export type MessageTemplate =
  'test_open' | 'interview_invite' | 'new_time' | 'second_try' | 'selected' | 'not_selected';

export type Message = {
  id: string;
  to_email: string;
  subject: string;
  body: string;
  status: 'queued' | 'sent' | 'failed' | 'simulated';
  created_at: string;
  sent_at: string | null;
};

export type Page<T> = { items: T[]; total: number; page: number; page_size: number };
export type PageQuery = { page: number; page_size: number };

/** When a candidate can join the interview. */
export type WindowInput = { starts_at: string; ends_at: string; time_zone: string };

export type DecisionBody = {
  outcome: Outcome;
  reason: string;
  version: number;
  confirm?: true;
  window?: WindowInput;
  message?: string;
};
export type DecisionResult = { stage: Stage; on_hold: boolean; version: number; message_queued: boolean };

export type PreviewBody = { template: MessageTemplate } & Partial<WindowInput>;
export type MessagePreview = { subject: string; body: string };

export type HelpAction = 'approve' | 'talk' | 'arrange';
export type HelpReplyBody = { action: HelpAction; reply?: string; meeting_url?: string };

export type PersonalLink = { url: string; expires_at: string };

/** `GET /applications/{id}/resume`. */
export type Resume = {
  filename: string;
  match_status: 'waiting' | 'ready' | 'unreadable' | 'failed';
  match_score: number | null;
  items: { skill_id: string; skill_name: string; result: 'matched' | 'unclear' | 'missing'; quote: string }[];
  skills_changed: boolean;
  is_simulated: boolean;
  note: string;
};

export type ResumeQuestion = {
  id: string;
  skill_id: string;
  asked_by: InterviewerRole;
  body: string;
  follow_up: string;
  expected_points: string[];
  /** The resume line it is about. */
  resume_quote: string;
  /** null while it is all from AI. */
  edited_at: string | null;
};

/** `GET /applications/{id}/resume-questions`. */
export type ResumeQuestions = {
  status: 'off' | 'no_resume' | 'not_started' | 'preparing' | 'ready' | 'failed';
  items: ResumeQuestion[];
  /** Questions that everyone gets. */
  must_ask: number;
  /** Resume questions that fit the approved mix. */
  planned: number;
  /** False once the interview has started. */
  can_edit: boolean;
  job: BackgroundJob | null;
};

export type ResumeQuestionPatch = Pick<ResumeQuestion, 'body' | 'follow_up' | 'expected_points'>;

/** `GET /campaigns/{id}/jobs/{id}/compare`. In the order that was asked: nobody is ranked. */
export type Comparison = {
  job: { job_id: string; title: string };
  steps: { step_id: string; kind: StepKind; name: string; weight: number; pass_mark: number }[];
  skills: { skill_id: string; name: string; weight: number }[];
  candidates: ComparedCandidate[];
};

export type ComparedCandidate = {
  application: Pick<Report, 'id' | 'name' | 'stage' | 'on_hold' | 'marks_hidden'> & {
    withdrawn: boolean;
    /** 0 to 100, not part of the score. */
    resume_match_score: number | null;
    score: {
      status: 'complete' | 'incomplete' | 'not_started';
      total: number | null;
      /** Without the steps that were left out. */
      steps: { step_id: string; score: number | null; below_pass_mark: boolean; not_asked: number }[];
    } | null;
  };
  experience_years: number | null;
  location: string;
  skills: SkillFinding[];
  recommendation: Recommendation | null;
  /** The team's ratings, from 1 to 5. Only skills that someone rated. */
  ratings: { skill_id: string; average: number; people: number }[];
};
