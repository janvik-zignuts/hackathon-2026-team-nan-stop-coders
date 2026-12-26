import type { CandidateType, Stage } from '@/lib/candidateStage';
import type { CameraCheckStatus } from '@/lib/cameraChecks';
import type { InterviewerRole } from '@/lib/interviewerRole';
import type { StepKind } from '@/lib/roundKind';

/** The parts of a transcript. */
export const REPORT_ROUNDS = ['interview', 'practical', 'discussion'] as const;
export type TranscriptRound = (typeof REPORT_ROUNDS)[number];

export const roundNames: Record<TranscriptRound, string> = {
  interview: 'Interview',
  practical: 'Practical task',
  discussion: 'Group discussion',
};

// The shapes of `GET /applications/{id}/report` and its actions are the API's own (snake_case).

export type ReportState =
  'not_started' | 'in_progress' | 'needs_team' | 'preparing' | 'ready' | 'failed' | 'no_answers' | 'removed';

/** Where the answer behind a reason or a quote is. All null when there is none. */
export type AnswerRef = {
  attempt_id: string | null;
  question_id: string | null;
  turn_id: string | null;
  /** Line of a work task's scoring guide, from 0. */
  criterion: number | null;
};

export type ReportReason = AnswerRef & { kind: 'strength' | 'explore' | null; text: string };

export type ReportText = {
  /** Can be empty: then show only the summary. */
  headline: string;
  summary: string;
  strengths: ReportReason[];
  to_explore: ReportReason[];
  skills_not_covered: { skill_id: string; name: string }[];
  next_questions: string[];
  /** Always shown with the text. */
  note: string;
  /** Marks or rounds changed since. */
  is_outdated: boolean;
  /** Made from the scores, without AI. */
  is_simulated: boolean;
  created_at: string;
};

export type ReportSkill = AnswerRef & {
  skill_id: string;
  name: string;
  weight: number;
  score: number | null;
  no_evidence: boolean;
  /** Exact words from an answer. */
  quote: string | null;
  reason: string | null;
  question: string | null;
  /** 1 to 5. null without a score. */
  level: number | null;
  /** Ready to show, such as "Solid", "Not tested" or "Not marked yet". */
  level_text: string;
};

export type ReportRound = {
  step_id: string;
  kind: StepKind;
  name: string;
  finished: boolean;
  left_out: boolean;
  /** Percent of the total, after the shares of left-out rounds were given to the others. */
  share: number;
  score: number | null;
  points: number | null;
  /** Only when a group discussion counts in this round. */
  parts: { interview: number | null; discussion: number | null; discussion_weight: number } | null;
  pass_mark: number;
  below_pass_mark: boolean;
  minutes: number | null;
  answers_to_mark: number;
  /** Above 0 there is no score, and that is not a zero. */
  not_asked: number;
};

/** One row of `GET /candidates`, with only what the list of reports uses. */
export type ReportPerson = {
  application_id: string;
  name: string;
  email: string;
  job: { id: string; name: string };
  /** False for someone without rounds. They never get a report. */
  has_interview: boolean;
  stage: Stage;
  /** Selected, rejected or withdrawn. */
  is_closed: boolean;
};

export type CheckReview = 'concern' | 'no_problem' | 'not_sure';

/** Something noticed during a round. It is not proof and changes no mark. */
export type ReportCheck = {
  id: string;
  source: 'warning' | 'voice_event';
  session_id: string | null;
  code: string;
  detail: string;
  seconds: number | null;
  /** The candidate's words. */
  explanation: string | null;
  happened_at: string;
  review: CheckReview | null;
  review_note: string | null;
};

/** One for each voice interview with camera checks. They are not part of `checks`. */
export type ReportCameraChecks = {
  session_id: string;
  status: CameraCheckStatus;
  is_review_suggested: boolean;
  critical_count: number;
  unreviewed_count: number;
  counts: { source: 'camera' | 'page'; type: string; severity: 'info' | 'warning' | 'critical'; count: number }[];
  started_at: string | null;
  ended_at: string | null;
};

export type Report = {
  id: string;
  campaign_id: string;
  name: string;
  job: { job_id: string; title: string };
  type: CandidateType;
  stage: Stage;
  on_hold: boolean;
  /** Sent back with a decision. */
  version: number;
  state: ReportState;
  /** A newer report is being made. */
  is_updating: boolean;
  error_code: string | null;
  can_make_again: boolean;
  /** An interviewer who has not rated yet gets no text, scores or skills. */
  marks_hidden: boolean;
  text: ReportText | null;
  finished_at: string | null;
  questions_answered: number;
  questions_total: number;
  /** `total` is null while a mark is missing. Never calculate it here. */
  score: { status: 'complete' | 'incomplete' | 'not_started'; total: number | null } | null;
  skills: ReportSkill[];
  rounds: ReportRound[];
  /** What AI could not judge in a voice interview. */
  limitations: string[];
  hints_used: number;
  checks: ReportCheck[];
  checks_to_review: number;
  /** Left out by a backend from before this field. */
  camera_checks?: ReportCameraChecks[];
  next_steps: string[];
  next_action: { code: string; text: string; who: 'team' | 'candidate' | 'nobody' };
  reviewed_at: string | null;
  reviewed_by: string | null;
  allowed: {
    can_decide: boolean;
    can_rate: boolean;
    can_change_marks: boolean;
    can_update: boolean;
    next_step: { id: string; kind: StepKind; name: string } | null;
  };
};

export const OUTCOMES = ['move_forward', 'select', 'hold', 'end_hold', 'reject'] as const;
export type Outcome = (typeof OUTCOMES)[number];

export type TimeWindow = { starts_at: string; ends_at: string; time_zone: string };

export type DecisionRequest = {
  outcome: Outcome;
  version: number;
  reason: string;
  /** "I understand and want to decide now", after the API asked for it. */
  confirm?: boolean;
  window?: TimeWindow;
};

export type Decision = {
  id: string;
  outcome: Outcome;
  reason: string;
  decided_by: string | null;
  created_at: string;
};

/** The emails a decision can send. */
export type DecisionEmail =
  'test_open' | 'interview_invite' | 'work_task_open' | 'discussion_next' | 'selected' | 'not_selected';

type Mark = { score: number | null; reason: string };

/** The hidden tests of one coding problem of a work task. */
export type ProblemResult = {
  /** From 1. */
  problem: number;
  /** Can be empty. */
  title: string;
  passed: number;
  total: number;
  compile_error: string;
  /** Can be empty. */
  note: string;
  /** Empty when the code could not be compiled. */
  tests: {
    number: number;
    input: string;
    expected: string;
    output: string;
    error: string;
    status: 'passed' | 'wrong_output' | 'too_slow' | 'crashed' | 'finished';
  }[];
};

/** `GET /applications/{id}/answers`, with only what the report shows. */
export type Answers = {
  marks_hidden: boolean;
  attempts: {
    attempt: { id: string; step_id: string; step_kind: StepKind; number: number; counted: boolean };
    test_answers: {
      question_id: string;
      type: 'choice' | 'written' | 'case' | 'code';
      skill_id: string;
      body: string;
      options: string[];
      answer: { option?: number | null; text?: string; language?: string; code?: string } | null;
      mark: Mark | null;
    }[];
    turns: {
      id: string;
      asked_by: InterviewerRole;
      kind: 'question' | 'follow_up' | 'own_answer';
      /** The question a follow-up belongs to. */
      parent_id: string | null;
      skill_id: string;
      body: string;
      /** Empty when skipped. */
      answer: string;
      mark: Mark | null;
    }[];
    not_asked: { question_id: string; skill_id: string; asked_by: InterviewerRole; body: string }[];
    criteria: { criterion: number; skill_id: string; text: string; mark: Mark | null }[];
    work: {
      text: string;
      link: string;
      /** By problem. Problems without code are left out. */
      code_answers: { problem: number; code: string }[];
      files: { id: string; filename: string }[];
      project_files: { path: string; content: string }[];
    } | null;
    /** Empty before the tests ran, without hidden tests, or while marks are hidden. It never means 0 passed. */
    code_results: ProblemResult[];
  }[];
};

/** `GET /voice-interviews/{id}/discussion-evaluation`, with only what the report shows. */
export type Discussion = {
  topic: string;
  score: { competencies: { code: string; name: string; score: number }[] } | null;
};

export type TranscriptTurn = {
  id: string;
  round: TranscriptRound;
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

// Compare

/** One skill of one person, as the AI read it. */
export type ComparedSkill = {
  skill_id: string;
  score: number | null;
  /** Exact words from an answer. */
  quote: string | null;
};

export type ComparedRecommendation = {
  label_text: string;
  confidence: 'low' | 'medium' | 'high';
  note: string;
  is_outdated: boolean;
};

/** `GET /campaigns/{id}/jobs/{id}/compare`. In the order that was asked: nobody is ranked. */
export type Comparison = {
  job: { job_id: string; title: string };
  steps: { step_id: string; kind: StepKind; name: string; weight: number; pass_mark: number }[];
  skills: { skill_id: string; name: string; weight: number }[];
  candidates: ComparedCandidate[];
};

export type ComparedCandidate = {
  application: {
    id: string;
    name: string;
    stage: Stage;
    on_hold: boolean;
    marks_hidden: boolean;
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
  skills: ComparedSkill[];
  recommendation: ComparedRecommendation | null;
  /** The team's ratings, from 1 to 5. Only skills that someone rated. */
  ratings: { skill_id: string; average: number; people: number }[];
};
