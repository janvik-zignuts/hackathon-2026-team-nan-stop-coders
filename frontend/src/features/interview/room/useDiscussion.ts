import { useIsSpeaking } from '@livekit/components-react';
import type { Room } from 'livekit-client';

import type { InterviewInfo, RoomDiscussion } from '../types';
import type { useInterviewEvents } from '../useInterviewEvents';
import type { useInterviewer } from './useInterviewer';
import { useLasting } from './useLasting';
import { useMutedTalk } from './useMutedTalk';
import type { PublishedDevice } from './usePublishedDevice';

/** A shorter silence is a breath. The person who spoke stays marked, so the table does not flicker. */
const BREATH_MS = 1500;

type DiscussionOptions = {
  room: Room;
  info: InterviewInfo;
  events: ReturnType<typeof useInterviewEvents>;
  interviewer: ReturnType<typeof useInterviewer>;
  microphone: PublishedDevice;
  /** The call is in its first part, everyone is there, and nothing is paused. */
  isOn: boolean;
};

/** Who is at the table, who speaks, and whether the candidate is asked, heard or on mute. */
export function useDiscussion({ room, info, events, interviewer, microphone, isOn }: DiscussionOptions) {
  const isOthersTalking = interviewer.activity === 'speaking';
  const isMicrophoneOff = isOn && !microphone.isOn;
  const isTalking = useIsSpeaking(room.localParticipant) && isOn && microphone.isOn && !isOthersTalking;
  const isQuiet = useLasting(!isOthersTalking, BREATH_MS);

  // Both are over by themselves: the candidate answers, or is heard again.
  if (isTalking && events.invitedBy !== null) events.clearInvite();
  if (microphone.isOn && events.muteReminder !== null) events.clearMuteReminder();

  const isHeardOnMute = useMutedTalk({
    track: microphone.track?.kind === 'audio' ? microphone.track : null,
    isOn: isMicrophoneOff && microphone.status === 'on' && !microphone.isBusy,
    isNoisy: isOthersTalking,
    onTalk: () => events.tell({ type: 'candidate.speaking_while_muted', payload: {} }),
  });

  const state = events.discussion;
  const getName = (id: string | null) =>
    state?.participants.find((person) => person.participant_id === id)?.display_name ?? interviewer.name;
  // Known before the call. The same list as in the message, so the table does not change when it arrives.
  const people =
    info.discussion?.people.map(({ name, is_moderator }) => ({ name, isModerator: is_moderator })) ??
    state?.participants.map(({ display_name, is_moderator }) => ({ name: display_name, isModerator: is_moderator })) ??
    [];

  const getMuteHint = () => {
    if (!isMicrophoneOff || events.muteReminder === 'no_microphone') return null;
    if (isHeardOnMute) return 'talking';
    return events.muteReminder === 'muted' || events.invitedBy !== null ? 'muted' : null;
  };

  const discussion: RoomDiscussion = {
    topic: info.discussion?.topic ?? state?.topic ?? interviewer.discussionTopic ?? '',
    phase: interviewer.discussionPhase ?? state?.phase ?? null,
    people,
    conclusion: info.discussion?.conclusion ?? null,
    stance: info.discussion?.candidate_stance ?? state?.candidate_stance ?? 'free',
    speakerName: isOn && !isTalking && !isQuiet ? getName(interviewer.speakerId) : null,
    invitedBy: events.invitedBy === null ? null : getName(events.invitedBy),
    isTalking,
    muteHint: getMuteHint(),
    hasInterviewNext: state?.has_interview_next ?? (!info.discussion || info.minutes > info.discussion.minutes),
    isLast: events.afterDiscussion === 'end',
  };
  return {
    discussion,
    /** The interviewers say that no microphone is in the call, although the browser has one. */
    isUnheard: isMicrophoneOff && events.muteReminder === 'no_microphone',
    reconnect: () => {
      events.clearMuteReminder();
      microphone.retry();
    },
  };
}
