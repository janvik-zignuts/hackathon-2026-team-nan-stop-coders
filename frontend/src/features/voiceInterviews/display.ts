import { plural } from '@/lib/plural';

import { integrityDetailsSchema } from './schema';
import type { EventReview, IntegrityItem, Invitation, Level, Recording, RecordingMode, VoiceInterview } from './types';

type BadgeInfo = { label: string; variant: 'secondary' | 'success' | 'warning' | 'destructive' | 'sun' | 'outline' };

export function invitationBadge({ state, is_no_show }: Invitation): BadgeInfo {
  if (is_no_show) return { label: 'Nobody joined', variant: 'warning' };
  const badges: Record<Invitation['state'], BadgeInfo> = {
    upcoming: { label: 'Not open yet', variant: 'secondary' },
    open: { label: 'Open now', variant: 'success' },
    running: { label: 'Going on now', variant: 'sun' },
    stopped: { label: 'Stopped early', variant: 'warning' },
    finished: { label: 'Over', variant: 'secondary' },
  };
  return badges[state];
}

export const INTERVIEW_BADGES: Record<VoiceInterview['status'], BadgeInfo> = {
  ready: { label: 'Joining', variant: 'secondary' },
  live: { label: 'Going on now', variant: 'sun' },
  finished: { label: 'Finished', variant: 'success' },
  failed: { label: 'Broke off', variant: 'warning' },
  no_show: { label: 'Nobody joined', variant: 'warning' },
};

/** Why it ended, in a sentence. Unknown reasons are left out. */
export const END_REASONS: Record<string, string> = {
  completed: 'All questions were asked.',
  time_up: 'The time was up.',
  candidate_ended: 'The candidate ended it.',
  abusive: 'It was ended because of abusive language.',
  candidate_left: 'The candidate left and did not come back.',
  candidate_paused: 'The candidate asked for a break and did not come back.',
  pause_limit: 'The pause time was used up.',
  no_show: 'Nobody joined.',
  error: 'A technical problem stopped it. This is not the fault of the candidate.',
};

export const RECORDING_MODES: Record<RecordingMode, string> = {
  audio: 'Voice only',
  video: 'Voice, camera and shared screen',
  off: 'No recording',
};

export const LEVELS: Record<Level, BadgeInfo> = {
  strong: { label: 'Strong', variant: 'success' },
  adequate: { label: 'Adequate', variant: 'secondary' },
  limited: { label: 'Limited', variant: 'warning' },
  not_shown: { label: 'Not shown', variant: 'outline' },
};

export const EVENT_REVIEWS: Record<EventReview, BadgeInfo> = {
  no_problem: { label: 'No problem', variant: 'success' },
  not_sure: { label: 'Not sure', variant: 'secondary' },
  concern: { label: 'Concern', variant: 'destructive' },
};

const EVENT_LABELS: Record<string, string> = {
  page_hidden: 'Opened another tab or window',
  page_visible: 'Came back to the interview',
  window_blurred: 'Used another window',
  fullscreen_left: 'Left full screen',
  connection_lost: 'Lost the connection',
  connection_back: 'Connected again',
  microphone_blocked: 'The microphone was blocked',
  camera_blocked: 'The camera was blocked',
  device_removed: 'A microphone or camera was removed',
  screen_share_started: 'Started to share the screen',
  screen_share_stopped: 'Stopped sharing the screen',
  paste: 'Tried to paste in the chat',
};
/** The interviewer can add categories, so an unknown one shows its own words. */
export function eventLabel(category: string): string {
  const words = category.replaceAll('_', ' ').trim();
  return EVENT_LABELS[category] ?? (words ? words[0].toUpperCase() + words.slice(1) : 'Event');
}

export const INTEGRITY_REVIEWS: Record<IntegrityItem['review_status'], BadgeInfo> = {
  unreviewed: { label: 'To check', variant: 'warning' },
  confirmed: { label: 'Confirmed', variant: 'destructive' },
  dismissed: { label: 'No problem', variant: 'success' },
};

/** Why there is no picture to show. */
export const PICTURE_PROBLEMS: Partial<Record<IntegrityItem['evidence_status'], string>> = {
  pending: 'The picture is still being saved.',
  lost: 'The picture could not be saved.',
  deleted: 'The picture was deleted, because its time to be kept is over.',
};

const DEVICES: Partial<Record<string, string>> = { 'cell phone': 'Phone', laptop: 'Laptop' };
const DIRECTIONS: Partial<Record<string, string>> = {
  left: 'To the left of the picture',
  right: 'To the right of the picture',
  up: 'Up',
  down: 'Down',
};
const percent = (share: number) => `${Math.round(share * 100)}%`;

/** What is known about a moment, in short sentences without a full stop. */
export function describeIntegrityItem({ type, details, duration_ms }: IntegrityItem): string[] {
  const { devices, people, faces, direction, confidence } = integrityDetailsSchema.parse(details);
  const count = Math.max(people, faces);
  return [
    ...devices.map(({ label, score }) => `${DEVICES[label] ?? label}, ${percent(score)} sure`),
    count > 1 && `${count} people`,
    direction && DIRECTIONS[direction],
    type.startsWith('gaze') &&
      `Where someone looks is a weak sign${confidence === null ? '' : `, ${percent(confidence)} sure`}`,
    duration_ms !== null && duration_ms >= 1000 && `For at least ${plural(Math.round(duration_ms / 1000), 'second')}`,
  ].filter((part): part is string => Boolean(part));
}

export function recordingState({ status, processing_status, expires_at }: Recording): string {
  if (processing_status === 'deleted' || (expires_at && new Date(expires_at).getTime() < Date.now()))
    return 'This recording was deleted, because its time to be kept is over.';
  if (status === 'failed' || processing_status === 'failed') return 'This recording did not work.';
  if (status !== 'complete') return 'Still recording.';
  return processing_status === 'waiting' ? 'The file is being prepared.' : '';
}

/** 1774000 is "29:34". */
export function formatLength(ms: number): string {
  const seconds = Math.round(ms / 1000);
  const minutes = Math.floor(seconds / 60);
  return `${minutes}:${String(seconds % 60).padStart(2, '0')}`;
}

export const isEnded = ({ status }: VoiceInterview) => status !== 'ready' && status !== 'live';
