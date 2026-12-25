import { useConnectionState, useDataChannel, useLocalParticipant, useVoiceAssistant } from '@livekit/components-react';
import { ConnectionState } from 'livekit-client';
import { useCallback, useEffect, useRef, useState } from 'react';

import { notify } from '@/lib/notify';

import { readAgentEvent, ROOM_TOPIC, writePageEvent, type PageEvent, type RoomQuestion } from './roomEvents';
import type { ChatMessage, RoomTime } from './types';
import type { Chat } from './useChat';

const CHAT_TIMEOUT_MS = 10_000;
const TYPING_EVERY_MS = 5000;
// A LiveKit data packet holds about 15 kB, and the envelope needs some of it.
const MAX_MESSAGE_BYTES = 14_000;

type AgentMessage = Parameters<NonNullable<Parameters<typeof useDataChannel<typeof ROOM_TOPIC>>[1]>>[0];

/** Our own messages with the interviewers: time, question, chat, pause and end. LiveKit does the rest. */
export function useInterviewEvents(sessionId: string, chat: Chat) {
  const { localParticipant } = useLocalParticipant();
  const { agent, agentAttributes } = useVoiceAssistant();
  const isConnected = useConnectionState() === ConnectionState.Connected;
  const [time, setTime] = useState<RoomTime | null>(null);
  const [question, setQuestion] = useState<RoomQuestion | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const newest = useRef({ sid: '', seq: 0 });
  const typingSentAt = useRef(0);
  const { add, setStatus } = chat;

  const onMessage = useCallback(
    ({ from, payload }: AgentMessage) => {
      if (!from?.isAgent) return;
      const event = readAgentEvent(payload);
      if (!event) return;
      // Each interviewer process counts from the start. An older number is a repeated message.
      if (newest.current.sid !== from.sid) newest.current = { sid: from.sid, seq: 0 };
      if (event.seq <= newest.current.seq) return;
      newest.current.seq = event.seq;

      const sync = (left: { time_left_s: number; is_paused: boolean; pause_left_s: number }) =>
        setTime({
          leftS: left.time_left_s,
          isPaused: left.is_paused,
          pauseLeftS: left.pause_left_s,
          syncedAt: Date.now(),
        });
      const setPaused = (isPaused: boolean, pauseLeftS: number) =>
        setTime((earlier) => {
          if (!earlier) return earlier;
          const passed = earlier.isPaused ? 0 : (Date.now() - earlier.syncedAt) / 1000;
          return { leftS: earlier.leftS - passed, isPaused, pauseLeftS, syncedAt: Date.now() };
        });

      switch (event.type) {
        case 'interview.state_changed':
          setQuestion(event.payload.question);
          sync(event.payload);
          break;
        case 'interview.question_started':
          setQuestion(event.payload);
          break;
        case 'interview.timer_sync':
          sync(event.payload);
          break;
        case 'interview.paused':
          setPaused(true, event.payload.left_s);
          break;
        case 'interview.resumed':
          setPaused(false, event.payload.left_s);
          break;
        case 'interview.chat_message': {
          const { message_id: id, text, is_code } = event.payload;
          const name = from.attributes['verviq.display_name'] ?? 'Interviewer';
          add({ id, sender: 'agent', name, text, is_code, sent_at: event.at, status: 'sent' });
          break;
        }
        case 'interview.chat_received':
          setStatus(event.payload.message_id, 'sent');
          break;
        case 'interview.error':
          setErrorMessage(event.payload.message);
          break;
        case 'interview.warning':
          if (event.payload.code === 'no_pause_left') notify.warning('You have used all of your pause time.');
          if (event.payload.code === 'chat_limit') {
            notify.warning('That was a lot of messages. Wait a moment, then send it again.');
            if (event.payload.message_id) setStatus(event.payload.message_id, 'failed');
          }
          break;
      }
    },
    [add, setStatus],
  );
  const { send: publish } = useDataChannel(ROOM_TOPIC, onMessage);

  const send = useCallback(
    (event: PageEvent, id: string = crypto.randomUUID()) =>
      publish(writePageEvent(event, { id, sessionId, sender: localParticipant.identity }), { reliable: true }),
    [publish, sessionId, localParticipant],
  );
  /** For messages that the interviewers can live without. */
  const tell = useCallback((event: PageEvent) => void send(event).catch(() => undefined), [send]);

  // Messages do not reach a page that comes later, so it asks each new interviewer for the whole state.
  const agentSid = agentAttributes?.['verviq.display_name'] ? agent?.sid : undefined;
  useEffect(() => {
    if (isConnected && agentSid) tell({ type: 'candidate.ready', payload: {} });
  }, [isConnected, agentSid, tell]);

  const deliver = ({ id, text, is_code }: ChatMessage) => {
    const payload = { text, is_code, question_id: question?.question_id ?? null };
    // Only a message that still waits changes, so a late timer does no harm.
    setTimeout(() => setStatus(id, 'failed', 'sending'), CHAT_TIMEOUT_MS);
    // The same ID each time, so a message that did arrive is not saved twice.
    send({ type: 'candidate.chat_message', payload }, id).catch(() => setStatus(id, 'failed'));
  };

  return {
    time,
    question,
    errorMessage: agentAttributes?.['verviq.error'] ?? errorMessage,
    tell,
    /** Whether the wish reached the room. The interviewers then say goodbye and end it. */
    requestEnd: () =>
      send({ type: 'candidate.end_requested', payload: {} }).then(
        () => true,
        () => false,
      ),
    setTyping: (isTyping: boolean) => {
      const now = Date.now();
      if (isTyping ? now - typingSentAt.current < TYPING_EVERY_MS : typingSentAt.current === 0) return;
      typingSentAt.current = isTyping ? now : 0;
      tell({ type: 'candidate.typing_changed', payload: { is_typing: isTyping } });
    },
    /** False when the message is too long to send in one piece. */
    sendMessage: (text: string, isCode: boolean) => {
      const size = new TextEncoder().encode(JSON.stringify(text)).length;
      if (size > MAX_MESSAGE_BYTES || text.length > 10_000) return false;
      const message: ChatMessage = {
        id: crypto.randomUUID(),
        sender: 'candidate',
        name: '',
        text,
        is_code: isCode,
        sent_at: new Date().toISOString(),
        status: 'sending',
      };
      typingSentAt.current = 0;
      add(message);
      deliver(message);
      return true;
    },
    retryMessage: (id: string) => {
      const message = chat.messages.find((item) => item.id === id);
      if (message?.status !== 'failed') return;
      setStatus(id, 'sending');
      deliver(message);
    },
  };
}
