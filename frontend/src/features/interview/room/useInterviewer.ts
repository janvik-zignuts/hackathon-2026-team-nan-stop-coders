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
  };
}
