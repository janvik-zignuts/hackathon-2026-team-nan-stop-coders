import type { Room } from 'livekit-client';
import { useEffect, useEffectEvent, useRef } from 'react';

import { fitsInRoom, ROOM_TOPIC, writePageEvent } from '../roomEvents';
import type { ChatMessage } from '../types';
import type { Chat } from '../useChat';

const RESEND_AFTER_MS = [4000, 8000];
const FAILED_AFTER_MS = 12_000;

type Timer = ReturnType<typeof setTimeout>;

/** Sends the candidate's messages until the interviewers confirm them. */
export function useChatDelivery({ room, sessionId, chat }: { room: Room; sessionId: string; chat: Chat }) {
  const timers = useRef(new Map<string, Timer[]>());

  /** No more tries for this message. */
  const stop = (id: string) => {
    timers.current.get(id)?.forEach((timer) => clearTimeout(timer));
    timers.current.delete(id);
  };

  // The same ID each time, so a message that did arrive is not saved twice.
  const write = ({ id, text, is_code, question_id }: ChatMessage) =>
    writePageEvent(
      { type: 'candidate.chat_message', payload: { text, is_code, question_id } },
      { id, sessionId, sender: room.localParticipant.identity },
    );

  const deliver = (message: ChatMessage) => {
    const { id } = message;
    const send = () =>
      // Tried again below
      void room.localParticipant
        .publishData(write(message), { reliable: true, topic: ROOM_TOPIC })
        .catch(() => undefined);
    stop(id);
    send();
    const giveUp = () => {
      stop(id);
      chat.setStatus(id, 'failed', 'sending');
    };
    timers.current.set(id, [
      ...RESEND_AFTER_MS.map((delay) => setTimeout(send, delay)),
      setTimeout(giveUp, FAILED_AFTER_MS),
    ]);
  };

  const failWaiting = useEffectEvent((ids: string[]) => ids.forEach((id) => chat.setStatus(id, 'failed', 'sending')));
  useEffect(() => {
    const running = timers.current;
    return () => {
      running.forEach((list) => list.forEach((timer) => clearTimeout(timer)));
      failWaiting([...running.keys()]);
      running.clear();
    };
  }, []);

  return {
    /** False when the message is too long to send in one piece. */
    send: (text: string, isCode: boolean, questionId: string | null) => {
      const message: ChatMessage = {
        id: crypto.randomUUID(),
        sender: 'candidate',
        name: '',
        text,
        is_code: isCode,
        question_id: questionId,
        sent_at: new Date().toISOString(),
        status: 'sending',
      };
      if (!fitsInRoom(text, write(message))) return false;
      chat.add(message);
      deliver(message);
      return true;
    },
    retry: (id: string) => {
      const message = chat.messages.find((item) => item.id === id);
      if (message?.status !== 'failed') return;
      chat.setStatus(id, 'sending');
      deliver(message);
    },
    /** The interviewers have it, or they refused it. */
    settle: (id: string, status: 'sent' | 'failed') => {
      stop(id);
      chat.setStatus(id, status);
    },
  };
}
