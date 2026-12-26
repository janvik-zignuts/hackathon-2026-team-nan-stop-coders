import { queryOptions, skipToken } from '@tanstack/react-query';

import type { Invitation, Recording, VoiceInterview } from '../types';
import { voiceInterviewsService } from './voiceInterviewsService';

const all = ['voiceInterviews'] as const;
const SLOW_POLL_MS = 15_000;
const EVALUATION_POLL_MS = 3_000;
/** An invitation can stay open for weeks before the candidate joins. */
const OPEN_POLL_MS = 60_000;
/** The links to pictures end after 5 minutes. */
const PICTURES_FRESH_MS = 4 * 60_000;
/** The longest time a browser timer can wait. */
const MAX_TIMER_MS = 2 ** 31 - 1;

const getMsToStart = ({ starts_at }: Invitation) => new Date(starts_at).getTime() - Date.now();

/** Asks once when the invitation opens, now and then while it is open, and often during the interview. */
function getInvitationPollDelay(invitation: Invitation | null | undefined): number | false {
  switch (invitation?.state) {
    case 'upcoming':
      // Never at once, because the clock of this computer can be ahead of the server.
      return Math.min(Math.max(getMsToStart(invitation), SLOW_POLL_MS), MAX_TIMER_MS);
    case 'open':
      return OPEN_POLL_MS;
    case 'running':
      return SLOW_POLL_MS;
    default:
      return false;
  }
}

/** Whether it can have changed by itself while this tab was hidden. */
function canInvitationChange(invitation: Invitation | null | undefined): boolean {
  if (invitation === undefined) return true;
  if (invitation?.state === 'upcoming') return getMsToStart(invitation) <= 0;
  return invitation?.state === 'open' || invitation?.state === 'running';
}

/** The interview goes on, or AI is still reading the answers. */
const isInterviewPending = ({ status, evaluation_status }: VoiceInterview) =>
  status === 'ready' || status === 'live' || evaluation_status === 'processing';

/** The file is still being made. */
export const isRecordingPending = ({ status, processing_status }: Recording) =>
  status !== 'failed' && (status !== 'complete' || processing_status === 'waiting');

export const voiceInterviewQueries = {
  invitation: (applicationId: string) =>
    queryOptions({
      queryKey: [...all, 'invitation', applicationId],
      queryFn: ({ signal }) => voiceInterviewsService.getInvitation(applicationId, { signal }),
      refetchInterval: ({ state }) => getInvitationPollDelay(state.data),
      refetchOnWindowFocus: ({ state }) => canInvitationChange(state.data),
    }),

  /** The ID in the key keeps the link of a replaced invitation from showing. A link stays the same, so it is read once. */
  invitationLink: (applicationId: string, invitationId: string) =>
    queryOptions({
      queryKey: [...all, 'invitationLink', applicationId, invitationId],
      queryFn: ({ signal }) => voiceInterviewsService.getInvitationLink(applicationId, { signal }),
      staleTime: ({ state }) => (state.data?.link ? Infinity : 0),
    }),

  hiringState: (applicationId: string, isEnabled: boolean) =>
    queryOptions({
      queryKey: [...all, 'hiringState', applicationId],
      queryFn: isEnabled ? ({ signal }) => voiceInterviewsService.getHiringState(applicationId, { signal }) : skipToken,
      // The rounds are set up on the page of the opening, so each visit asks again.
      staleTime: 0,
    }),

  /** The first try is not seen here: `useInvitation` asks again when the candidate has joined. */
  list: (applicationId: string) =>
    queryOptions({
      queryKey: [...all, 'list', applicationId],
      queryFn: ({ signal }) => voiceInterviewsService.list(applicationId, { signal }),
      refetchInterval: ({ state }) => (state.data?.some(isInterviewPending) ? SLOW_POLL_MS : false),
      refetchOnWindowFocus: ({ state }) => !state.data || state.data.some(isInterviewPending),
    }),

  /** Asked once for each visit, because each request is recorded as someone reading it. */
  transcript: (id: string) =>
    queryOptions({
      queryKey: [...all, 'transcript', id],
      queryFn: ({ signal }) => voiceInterviewsService.getTranscript(id, { signal }),
      staleTime: Infinity,
      refetchOnWindowFocus: false,
      refetchOnReconnect: false,
    }),

  events: (id: string) =>
    queryOptions({
      queryKey: [...all, 'events', id],
      queryFn: ({ signal }) => voiceInterviewsService.listEvents(id, { signal }),
    }),

  integrity: (id: string) =>
    queryOptions({
      queryKey: [...all, 'integrity', id],
      queryFn: ({ signal }) => voiceInterviewsService.getIntegrity(id, { signal }),
    }),

  /** Read only when someone opens it, because each request is recorded as someone reading it. */
  integrityTimeline: (id: string) =>
    queryOptions({
      queryKey: [...all, 'integrityTimeline', id],
      queryFn: ({ signal }) => voiceInterviewsService.getIntegrityTimeline(id, { signal }),
      staleTime: PICTURES_FRESH_MS,
      refetchOnWindowFocus: false,
      refetchOnReconnect: false,
    }),

  evaluation: (id: string) =>
    queryOptions({
      queryKey: [...all, 'evaluation', id],
      queryFn: ({ signal }) => voiceInterviewsService.getEvaluation(id, { signal }),
      refetchInterval: ({ state }) => {
        if (state.data?.status === 'processing') return EVALUATION_POLL_MS;
        // It opens as soon as this person has rated, which happens in another part of the page.
        return state.data?.marks_hidden ? SLOW_POLL_MS : false;
      },
    }),

  discussionScore: (id: string) =>
    queryOptions({
      queryKey: [...all, 'discussionScore', id],
      queryFn: ({ signal }) => voiceInterviewsService.getDiscussionScore(id, { signal }),
      refetchInterval: ({ state }) => {
        if (state.data?.state === 'processing') return EVALUATION_POLL_MS;
        return state.data?.marks_hidden || state.data?.state === 'waiting' ? SLOW_POLL_MS : false;
      },
    }),

  recordings: (applicationId: string) =>
    queryOptions({
      queryKey: [...all, 'recordings', applicationId],
      queryFn: ({ signal }) => voiceInterviewsService.listRecordings(applicationId, { signal }),
      refetchInterval: ({ state }) => (state.data?.some(isRecordingPending) ? SLOW_POLL_MS : false),
    }),
};
