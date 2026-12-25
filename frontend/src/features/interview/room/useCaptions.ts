import { RoomEvent, type Room, type TextStreamHandler } from 'livekit-client';
import { useEffect, useState } from 'react';

import type { Caption } from '../types';

const TOPIC = 'lk.transcription';
const MAX_CAPTIONS = 60;

/** Collects what everyone says from joining on, also while the captions are hidden. */
export function useCaptions(room: Room): Caption[] {
  const [captions, setCaptions] = useState<Caption[]>([]);

  useEffect(() => {
    // The newest stream of a segment wins: the candidate's words come again and again, each time more complete.
    const newest = new Map<string, string>();

    const show = (id: string, change: Omit<Caption, 'id'>) =>
      setCaptions((earlier) => {
        const isKnown = earlier.some((caption) => caption.id === id);
        // The name stays the one of the person who spoke then.
        if (isKnown) return earlier.map((caption) => (caption.id === id ? { ...caption, text: change.text } : caption));
        return [...earlier, { id, ...change }].slice(-MAX_CAPTIONS);
      });

    const onStream: TextStreamHandler = async (reader, { identity }) => {
      const id = reader.info.attributes?.['lk.segment_id'] ?? reader.info.id;
      const isMine = identity === room.localParticipant.identity;
      const speaker = room.getParticipantByIdentity(identity)?.attributes['verviq.display_name'];
      const name = isMine ? 'You' : (speaker ?? 'Interviewer');
      newest.set(id, reader.info.id);
      let text = '';
      try {
        for await (const part of reader) {
          if (newest.get(id) !== reader.info.id) return;
          text += part;
          if (text.trim()) show(id, { isMine, name, text });
        }
      } catch {
        // The connection dropped in the middle of a sentence. What was said so far stays.
      }
      if (newest.get(id) === reader.info.id) newest.delete(id);
    };

    const onDisconnected = () => newest.clear();
    room.registerTextStreamHandler(TOPIC, onStream);
    room.on(RoomEvent.Disconnected, onDisconnected);
    return () => {
      room.unregisterTextStreamHandler(TOPIC);
      room.off(RoomEvent.Disconnected, onDisconnected);
    };
  }, [room]);

  return captions;
}
