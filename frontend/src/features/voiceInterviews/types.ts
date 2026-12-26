// Answers of the hiring team's voice interview endpoints (backend/src/voice_interviews/schemas.py and
// backend/src/recordings/schemas.py). Every text in them is plain text: never show it as HTML.

import type { CameraCheckStatus } from '@/lib/cameraChecks';

export type RecordingMode = 'off' | 'audio' | 'video';
export type InterviewerRole = 'hr' | 'domain' | 'manager' | 'technical' | 'culture';

export type InvitationQuestion = { text: string; skill: string; asked_by: InterviewerRole; is_practical: boolean };

export type Invitation = {
  id: string;
  state: 'upcoming' | 'open' | 'running' | 'stopped' | 'finished';
  starts_at: string;
  ends_at: string;
  time_zone: string;
  minutes: number;
  recording_mode: RecordingMode;
  questions: InvitationQuestion[];
  /** Left out or null for an invitation from before camera checks existed, which means off. */
  proctoring?: { is_enabled: boolean } | null;
  consented_at: string | null;
  /** The time passed and nobody joined. */
  is_no_show: boolean;
};

/** The time and the minutes come from the interview round. It replaces everything, so send what should stay. */
export type InvitationInput = {
  /** Without `settings`: they are part of the round, and the API refuses them here. */
  proctoring: { is_enabled: boolean };
  /** Extra ones for this person. */
  questions: InvitationQuestion[];
};

/** Whoever has one of these can take the interview. Never store them in the browser. */
export type InvitationLink = { url: string; code: string };
export type CreatedInvitation = InvitationLink & { invitation: Invitation };

export type InvitationLinkResult = {
  link: InvitationLink | null;
  /**
   * `none`: no active invitation. `closed`: finished, stopped or the time has passed. `not_recoverable`: the link
   * still works, but the API cannot show it.
   */
  unavailable_reason: 'none' | 'closed' | 'not_recoverable' | null;
};

/** What decides whether a person can be invited. */
export type HiringState = {
  jobId: string | null;
  hasRounds: boolean;
  /** Selected, rejected or withdrawn. */
  isClosed: boolean;
};

export type EvaluationStatus = 'none' | 'processing' | 'ready' | 'failed';

/** The score of a group discussion, with only what this page shows. */
export type DiscussionScore = {
  state: 'waiting' | 'processing' | 'ready' | 'insufficient_evidence' | 'failed' | 'no_consent';
  /** An interviewer has to rate first. `score` is null then. */
  marks_hidden: boolean;
  topic: string;
  /** Each score is from 1 to 5. */
  score: { overall: number | null; competencies: { code: string; name: string; score: number }[] } | null;
};

/** One try of the interview. */
export type VoiceInterview = {
  id: string;
  attempt_id: string;
  status: 'ready' | 'live' | 'finished' | 'failed' | 'no_show';
  end_reason: string | null;
  recording_mode: RecordingMode;
  started_at: string | null;
  ended_at: string | null;
  evaluation_status: EvaluationStatus;
};

export type TranscriptQuestion = {
  id: string;
  position: number;
  parent_id: string | null;
  asked_by: string;
  origin: string;
  skill: string;
  text: string;
  answer: string;
  status: string | null;
  asked_at: string;
  answered_at: string | null;
};
export type TranscriptLine = {
  id: string;
  speaker: 'candidate' | 'agent';
  name: string;
  text: string;
  was_interrupted: boolean;
  started_at: string;
  ended_at: string;
};
export type TranscriptMessage = {
  id: string;
  sender: 'candidate' | 'agent';
  name: string;
  text: string;
  is_code: boolean;
  question_id: string | null;
  sent_at: string;
};
export type Transcript = {
  session: VoiceInterview;
  questions: TranscriptQuestion[];
  lines: TranscriptLine[];
  chat: TranscriptMessage[];
};

export type EventReview = 'concern' | 'no_problem' | 'not_sure';
export type InterviewEvent = {
  id: string;
  /** Only `integrity` can be reviewed. */
  type: string;
  category: string;
  detail: string;
  turn_id: string | null;
  happened_at: string;
  confidence: number | null;
  review: EventReview | null;
  review_note: string | null;
  reviewed_at: string | null;
};
export type EventReviewInput = { eventId: string; review: EventReview; note: string };

/** The camera checks of one interview, in numbers (backend/src/proctoring/schemas.py). */
export type Integrity = {
  status: CameraCheckStatus;
  /** Someone should look at the timeline. Never a result. */
  is_review_suggested: boolean;
  camera_off_seconds: number;
};
export type IntegrityReview = 'confirmed' | 'dismissed';
export type IntegrityItem = {
  id: string;
  source: 'camera' | 'page';
  type: string;
  occurred_at: string;
  /** How long it had lasted when it was noted, not in total. */
  duration_ms: number | null;
  /** Depends on `type`. Read it through `describeIntegrityItem`. */
  details: Record<string, unknown>;
  /** Only a picture for context, not something noticed. */
  is_snapshot: boolean;
  evidence_status: 'none' | 'pending' | 'uploaded' | 'lost' | 'deleted';
  /** Works for 5 minutes. Never store it. */
  snapshot_url: string | null;
  recording: { recording_id: string; offset_ms: number } | null;
  can_review: boolean;
  review_status: 'unreviewed' | IntegrityReview;
  review_note: string | null;
  reviewed_at: string | null;
};
export type IntegrityTimeline = { items: IntegrityItem[]; is_live: boolean; server_now: string };
export type IntegrityReviewInput = { eventId: string; status: IntegrityReview; note: string };

export type Level = 'strong' | 'adequate' | 'limited' | 'not_shown';
export type Evaluation = {
  summary: string;
  questions: { turn_id: string; level: Level; evidence: string; reason: string; missing: string }[];
  skills: { skill: string; level: Level; evidence: string; reason: string }[];
  limitations: string[];
  hints_used: number;
  unanswered: number;
  updated_at: string;
};
export type EvaluationResult = {
  status: EvaluationStatus;
  evaluation: Evaluation | null;
  /** True until this interviewer has rated the candidate. */
  marks_hidden: boolean;
};

export type Recording = {
  id: string;
  /** A new part starts when an earlier one broke off. */
  part: number;
  mode: 'audio' | 'video';
  status: 'starting' | 'active' | 'ending' | 'complete' | 'failed';
  /** `ready` and `original` can be played. */
  processing_status: 'waiting' | 'ready' | 'original' | 'failed' | 'deleted';
  file_format: string;
  duration_ms: number | null;
  started_at: string | null;
  error_code: string | null;
  expires_at: string | null;
};
/** Works for a few minutes. Ask for a new one each time, and do not store it. */
export type RecordingLink = { url: string; expires_at: string; mime_type: string };
