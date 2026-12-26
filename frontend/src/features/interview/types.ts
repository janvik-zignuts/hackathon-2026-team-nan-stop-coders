import type { LocalAudioTrack, LocalVideoTrack } from 'livekit-client';

// Answers of the candidate's interview endpoints (backend/src/voice_interviews/schemas.py).

export type InterviewerRole = 'hr' | 'domain' | 'manager' | 'technical' | 'culture';
export type RecordingMode = 'off' | 'audio' | 'video';

export type Notice = {
  title: string;
  version: number;
  sections: { heading: string; items: string[] }[];
};

export type DiscussionStance = 'free' | 'assigned_for' | 'assigned_against';

/** The group discussion with AI people. In older calls an interview follows it. Never says who takes which side. */
export type DiscussionInfo = {
  topic: string;
  brief: string;
  /** Already part of the minutes of the interview. */
  minutes: number;
  format: 'free_flow' | 'structured';
  conclusion: 'candidate_summarises' | 'moderator_summarises' | 'none';
  /** Only in older calls. Left out means free. */
  candidate_stance?: DiscussionStance;
  people: { name: string; is_moderator: boolean; is_ai: boolean }[];
};

export type InterviewInfo = {
  state: 'upcoming' | 'open' | 'running' | 'stopped' | 'finished';
  first_name: string;
  company: string;
  job_title: string;
  minutes: number;
  starts_at: string;
  ends_at: string;
  waiting_room_at: string;
  time_zone: string;
  server_now: string;
  recording_mode: RecordingMode;
  /** For the recording or for camera checks. Only right after the consent. Read it through `usesCamera`. */
  needs_camera?: boolean;
  /**
   * Announced by the backend and not built yet, so the names can still change. Left out means that nobody has to turn
   * the camera on. Read it through `requiresCamera`.
   */
  proctoring?: { is_mandatory: boolean; can_skip_reason: 'excused' | 'unavailable' | null } | null;
  /** One to five. Each role is there once at most, and the hiring team can choose the names. */
  interviewers: { name: string; role: InterviewerRole }[];
  consent: {
    is_needed: boolean;
    version: number;
    notice: Notice;
    data_notice: Notice | null;
    monitoring_notice: Notice | null;
    /** Camera checks (proctoring). Only there while the candidate still has to agree to them. */
    proctoring_notice?: Notice | null;
  };
  next_steps: string;
  /** Left out by a backend that does not have discussions yet. */
  discussion?: DiscussionInfo | null;
};

export type InvitationKey = { token: string } | { code: string };

export type ConsentInput = {
  version: number;
  accepted: true;
  monitoring_version: number | null;
  /** Null when there was no `proctoring_notice`. A no does not stop the interview. */
  accept_proctoring: boolean | null;
};

/** What the page needs to enter the LiveKit room. The token lives in memory only. */
export type JoinDetails = {
  session_id: string;
  url: string;
  token: string;
  is_new: boolean;
  /** Set while the interviewer waits for a look around the room. Left out by a backend without camera checks. */
  scan?: ScanTask | null;
};

export type ScanTask = { seconds: number; check_every_seconds: number };

export type ScanCheck = {
  /** True once the look around is over, or took too long. */
  is_interviewer_sent: boolean;
  is_scanning: boolean;
  /** The issues are names such as `scan_device_detected`. The backend can add new ones. */
  result: { status: 'passed' | 'issues_found' | 'skipped'; issues: string[] } | null;
};

export type SavedChatMessage = {
  id: string;
  sender: 'candidate' | 'agent';
  name: string;
  text: string;
  is_code: boolean;
  question_id: string | null;
  sent_at: string;
};

export type SessionState = {
  session_id: string | null;
  status: 'ready' | 'live' | 'finished' | 'failed' | 'no_show' | null;
  end_reason: string | null;
  is_saved: boolean;
  chat: SavedChatMessage[];
};

export type BrowserEventKind =
  | 'page_hidden'
  | 'page_visible'
  | 'window_blurred'
  | 'fullscreen_left'
  | 'connection_lost'
  | 'connection_back'
  | 'microphone_blocked'
  | 'camera_blocked'
  | 'device_removed'
  | 'screen_share_started'
  | 'screen_share_stopped'
  /** Only that they tried. Never the text. */
  | 'paste';

export type BrowserEvent = {
  id: string;
  kind: BrowserEventKind;
  at: string;
  seconds: number | null;
  is_sharing: boolean;
};

export type ChatMessage = SavedChatMessage & { status: 'sent' | 'sending' | 'failed' };

export type RoomTime = {
  leftS: number;
  /** Of the group discussion, while it runs. `leftS` is for the whole call. */
  discussionLeftS: number | null;
  isPaused: boolean;
  pauseLeftS: number;
  /** Clock of this page. */
  syncedAt: number;
};

/** Where a step stands among the screens before the call. */
export type StepPosition = { number: number; total: number; name: string };

// The candidate's own microphone and camera. One store owns the tracks from the test until the end of the
// interview, so the browser asks for permission once. `livekit-client` is imported here for its types only.

export type MediaIssueCode =
  'blocked' | 'blocked_by_system' | 'not_found' | 'in_use' | 'timed_out' | 'unsupported' | 'unknown';

export type MediaIssue = {
  code: MediaIssueCode;
  title: string;
  text: string;
  /** What to do, for this browser and this system. */
  steps: string[];
};

export type MediaDevice<T> = {
  status: 'off' | 'asking' | 'on' | 'problem';
  track: T | null;
  issue: MediaIssue | null;
  /** Of the device in use, when the browser tells it. */
  deviceId: string | null;
};

export type MediaState = {
  microphone: MediaDevice<LocalAudioTrack>;
  camera: MediaDevice<LocalVideoTrack>;
};

export type MediaKind = keyof MediaState;

export type MediaStore = {
  subscribe: (onChange: () => void) => () => void;
  getState: () => MediaState;
  /** Asks for what is not on yet. Call it from a click. Never rejects: a problem is in the state. */
  open: (wants: { camera: boolean }) => Promise<void>;
  /** Uses another device. The track stays the same object where the browser allows it. */
  choose: (kind: MediaKind, deviceId: string) => Promise<void>;
  /** Tries one device again, after a problem or when it went silent. Call it from a click. */
  retry: (kind: MediaKind) => Promise<void>;
  /** Volume of the microphone now, from 0 to 1. Cheap: read it on every animation frame. */
  readLevel: () => number;
  /** Stops every track and the audio context. The store can be opened again. */
  close: () => void;
};

// The room on screen. `RoomSection` knows the call, `RoomView` only draws these props.

export type RoomPhase =
  /** Connecting for the first time. */
  | 'connecting'
  /** In the room, and no interviewer is there yet. */
  | 'waiting'
  | 'live'
  /** The candidate lost the connection. LiveKit tries again. */
  | 'reconnecting'
  /** An interviewer was there and is gone. The server sends another within about a minute. */
  | 'interviewer_lost'
  | 'paused'
  /** The interviewers say goodbye and the last answer is saved. */
  | 'ending';

export type RoomActivity = 'speaking' | 'listening' | 'thinking' | 'idle';

export type RoomNotice = {
  id: string;
  tone: 'warning' | 'danger';
  text: string;
  /** What to do, one by one. */
  steps?: string[];
  action?: { label: string; onClick: () => void; isBusy?: boolean };
};

export type RoomToggle = { isOn: boolean; isBusy?: boolean; onToggle: () => void };

export type Caption = { id: string; isMine: boolean; name: string; text: string };

export type RoomChat = {
  messages: ChatMessage[];
  /** Kept outside, so closing the chat or joining again does not lose it. */
  draft: string;
  onDraft: (text: string) => void;
  canSend: boolean;
  /** False when the message is too long. */
  onSend: (text: string) => boolean;
  onRetry: (id: string) => void;
  onTyping: (isTyping: boolean) => void;
  /** They tried to paste, which the chat does not allow. */
  onPasteRefused: () => void;
};

/** Someone at the table of the group discussion, without the candidate. No two have the same name. */
export type DiscussionPerson = { name: string; isModerator: boolean };

export type RoomDiscussion = {
  topic: string;
  phase: string | null;
  people: DiscussionPerson[];
  conclusion: DiscussionInfo['conclusion'] | null;
  stance: DiscussionStance;
  /** Which AI person speaks now. */
  speakerName: string | null;
  /** Who asked the candidate to speak. Null once they answer. */
  invitedBy: string | null;
  /** The candidate speaks, and is heard. */
  isTalking: boolean;
  /** The banner about the microphone that is off. */
  muteHint: 'muted' | 'talking' | null;
  hasInterviewNext: boolean;
  /** The discussion is over, and so is the call. */
  isLast: boolean;
};

export type RoomViewProps = {
  info: InterviewInfo;
  /** The room is covered, or the warning for leaving or the end of the time is open. No other dialog may be open then. */
  isLocked: boolean;
  phase: RoomPhase;
  /** Who leads now. Null until an interviewer is in the room. */
  leadName: string | null;
  activity: RoomActivity;
  /** Volume of the interviewer now, from 0 to 1. Read it on every animation frame, never through state. */
  readVoiceLevel: () => number;
  time: RoomTime | null;
  isRecording: boolean;
  question: { number: number; text: string; is_practical: boolean } | null;
  /** Problems that stay until they are solved, the most urgent first. */
  notices: RoomNotice[];
  microphone: RoomToggle;
  /** Left out when the interview does not use the camera. The track is null while it is off. */
  camera?: RoomToggle & {
    track: LocalVideoTrack | null;
    /** The candidate may turn it on, but not off. */
    isRequired: boolean;
  };
  /** Left out when the browser cannot share a screen, such as on a phone. */
  sharing?: RoomToggle & { track: LocalVideoTrack | null };
  /** Collected since the page joined, the newest last. */
  captions: Caption[];
  chat: RoomChat;
  /** Leaving the page also starts a pause. */
  pause: {
    reason: 'asked' | 'left_page' | null;
    isBusy: boolean;
    onResume: () => void;
    /** Only the group discussion has a button for it. */
    onPause: () => void;
  };
  /** Ends the interview for good. The view asks for confirmation first. */
  onLeave: () => void;
};

/** The group discussion on screen. It has the same call as the interview after it. */
export type DiscussionViewProps = RoomViewProps & {
  discussion: RoomDiscussion;
  /** Volume of the candidate's own microphone, from 0 to 1. */
  readOwnLevel: () => number;
};
