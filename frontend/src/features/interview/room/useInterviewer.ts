import { useVoiceAssistant } from '@livekit/components-react';
import { RemoteAudioTrack } from 'livekit-client';

import type { RoomActivity } from '../types';

const ACTIVITIES: Partial<Record<string, RoomActivity>> = {
  speaking: 'speaking',
  listening: 'listening',
  thinking: 'thinking',
};

/** The interviewer who leads now. One agent plays all of them, and its attributes are the truth about it. */
export function useInterviewer() {
  const { agent, state, audioTrack } = useVoiceAssistant();
  const attributes = agent?.attributes;
  const name = attributes?.['verviq.display_name'] || null;
  const track = audioTrack?.publication?.track;
  return {
    name,
    /** Only when it is ready for our messages: it sets its name after it starts to listen. */
    sid: name ? agent?.sid : undefined,
    activity: ACTIVITIES[state] ?? 'idle',
    voice: track instanceof RemoteAudioTrack ? track : null,
    recording: attributes?.['verviq.recording'],
    hasEnded: Boolean(attributes?.['verviq.ended']),
    error: attributes?.['verviq.error'],
    /** Only in a call that starts with a group discussion: `discussion`, then `interview`. */
    stage: attributes?.['verviq.stage'] || null,
    discussionPhase: attributes?.['verviq.gd.phase'] || null,
    discussionTopic: attributes?.['verviq.gd.topic'] || null,
    /** Who speaks in the discussion, or spoke last. */
    speakerId: attributes?.['verviq.gd.speaker_id'] || null,
  };
}
