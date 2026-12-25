// Answers of the candidate's interview endpoints (backend/src/voice_interviews/schemas.py).

export type InterviewerRole = 'hr' | 'domain' | 'manager' | 'technical' | 'culture';
export type RecordingMode = 'off' | 'audio' | 'video';

export type Notice = {
  title: string;
  version: number;
  sections: { heading: string; items: string[] }[];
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
  interviewers: { name: string; role: InterviewerRole }[];
  consent: {
    is_needed: boolean;
    version: number;
    notice: Notice;
    data_notice: Notice | null;
    monitoring_notice: Notice | null;
  };
  next_steps: string;
};

export type InvitationKey = { token: string } | { code: string };

export type ConsentInput = { version: number; accepted: true; monitoring_version: number | null };

/** What the page needs to enter the LiveKit room. The token lives in memory only. */
export type JoinDetails = { session_id: string; url: string; token: string; is_new: boolean };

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
  | 'connection_lost'
  | 'connection_back'
  | 'microphone_blocked'
  | 'camera_blocked'
  | 'device_removed';

export type BrowserEvent = {
  id: string;
  kind: BrowserEventKind;
  at: string;
  seconds: number | null;
  is_sharing: boolean;
};

export type Devices = { microphoneId?: string; cameraId?: string };

export type ChatMessage = Omit<SavedChatMessage, 'question_id'> & { status: 'sent' | 'sending' | 'failed' };

export type RoomTime = {
  leftS: number;
  isPaused: boolean;
  pauseLeftS: number;
  /** Clock of this page. */
  syncedAt: number;
};
