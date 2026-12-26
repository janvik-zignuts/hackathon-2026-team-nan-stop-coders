import { RoomEvent, type RemoteParticipant, type Room } from 'livekit-client';
import { useEffect, useEffectEvent, useRef, useState } from 'react';

import { notify } from '@/lib/notify';

import { useChatDelivery } from './room/useChatDelivery';
import {
  readAgentEvent,
  readProctorWarning,
  ROOM_TOPIC,
  writePageEvent,
  type DiscussionState,
  type PageEvent,
  type RoomQuestion,
} from './roomEvents';
import type { RoomTime } from './types';
import type { Chat } from './useChat';

const TYPING_EVERY_MS = 5000;
const READY_EVERY_MS = 2000;
const MAX_READY = 10;
/** The next question normally starts sooner. If not, none is open any more. */
const QUESTION_GONE_MS = 8000;
/** A wish to go on without an answer. The button works again after it. */
const ANSWER_MS = 5000;

type InterviewEventsOptions = {
  room: Room;
  sessionId: string;
  chat: Chat;
  isConnected: boolean;
  /** Of the interviewer that is ready for messages. */
  interviewerSid: string | undefined;
  /** Shares a screen or chooses one, so a hidden page does not mean that they left. */
  isExcused: boolean;
};

/** Our own messages with the interviewers: time, question, chat, pause and end. LiveKit does the rest. */
export function useInterviewEvents(options: InterviewEventsOptions) {
  const { room, sessionId, chat, isConnected, interviewerSid, isExcused } = options;
  const delivery = useChatDelivery({ room, sessionId, chat });
  const [time, setTime] = useState<RoomTime | null>(null);
  const [question, setQuestion] = useState<RoomQuestion | null>(null);
  const [pauseReason, setPauseReason] = useState<'asked' | 'left_page' | null>(null);
  const [isPauseBusy, setIsPauseBusy] = useState(false);
  const [recording, setRecording] = useState<string | null>(null);
  const [hasEnded, setHasEnded] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [discussion, setDiscussion] = useState<DiscussionState | null>(null);
  /** The ID of who asked the candidate to speak. */
  const [invitedBy, setInvitedBy] = useState<string | null>(null);
  const [muteReminder, setMuteReminder] = useState<'muted' | 'no_microphone' | null>(null);
  const [afterDiscussion, setAfterDiscussion] = useState<'interview' | 'end' | null>(null);
  const newest = useRef({ sid: '', seq: 0 });
  const hasState = useRef(false);
  const typingSentAt = useRef(0);
  const questionTimer = useRef<ReturnType<typeof setTimeout>>(undefined);

  const send = (event: PageEvent) => {
    const { localParticipant } = room;
    const data = writePageEvent(event, { id: crypto.randomUUID(), sessionId, sender: localParticipant.identity });
    return localParticipant.publishData(data, { reliable: true, topic: ROOM_TOPIC });
  };
  /** For messages that the interviewers can live without. */
  const tell = (event: PageEvent) => void send(event).catch(() => undefined);

  const showQuestion = (next: RoomQuestion | null) => {
    clearTimeout(questionTimer.current);
    setQuestion(next);
  };

  const sync = (left: {
    time_left_s: number;
    is_paused: boolean;
    pause_left_s: number;
    discussion_time_left_s?: number;
  }) => {
    setTime({
      leftS: left.time_left_s,
      discussionLeftS: left.discussion_time_left_s ?? null,
      isPaused: left.is_paused,
      pauseLeftS: left.pause_left_s,
      syncedAt: Date.now(),
    });
    if (!left.is_paused) setPauseReason(null);
  };

  const setPaused = (isPaused: boolean, pauseLeftS: number) => {
    setIsPauseBusy(false);
    setTime((earlier) => {
      if (!earlier) return earlier;
      const passed = earlier.isPaused ? 0 : (Date.now() - earlier.syncedAt) / 1000;
      const { leftS, discussionLeftS } = earlier;
      return {
        leftS: leftS - passed,
        discussionLeftS: discussionLeftS === null ? null : discussionLeftS - passed,
        isPaused,
        pauseLeftS,
        syncedAt: Date.now(),
      };
    });
  };

  const onMessage = useEffectEvent((payload: Uint8Array, from: RemoteParticipant) => {
    const event = readAgentEvent(payload);
    if (!event) return;
    // Each interviewer process counts from the start. An older number is a repeated message.
    if (newest.current.sid !== from.sid) newest.current = { sid: from.sid, seq: 0 };
    if (event.seq <= newest.current.seq) return;
    newest.current.seq = event.seq;

    switch (event.type) {
      case 'interview.state_changed':
        hasState.current = true;
        // The closing talk has no question of its own.
        showQuestion(event.payload.phase === 'closing' ? null : event.payload.question);
        sync(event.payload);
        setIsPauseBusy(false);
        setErrorMessage(null);
        if (event.payload.is_recording) setRecording('active');
        break;
      case 'interview.question_started':
        showQuestion(event.payload);
        break;
      case 'interview.question_completed': {
        const { question_id: id } = event.payload;
        clearTimeout(questionTimer.current);
        questionTimer.current = setTimeout(
          () => setQuestion((open) => (open?.question_id === id ? null : open)),
          QUESTION_GONE_MS,
        );
        break;
      }
      case 'interview.agent_changed':
        // The attributes of the interviewer change just before, and they also reach a page that joins later.
        break;
      case 'interview.timer_sync':
        sync(event.payload);
        break;
      case 'interview.recording_changed':
        setRecording(event.payload.state);
        break;
      case 'interview.paused':
        setPaused(true, event.payload.left_s);
        setPauseReason(event.payload.reason === 'left_page' ? 'left_page' : 'asked');
        break;
      case 'interview.resumed':
        setPaused(false, event.payload.left_s);
        setPauseReason(null);
        break;
      case 'interview.chat_message': {
        const { message_id: id, text, is_code, question_id } = event.payload;
        const name = from.attributes['verviq.display_name'] ?? 'Interviewer';
        chat.add({ id, sender: 'agent', name, text, is_code, question_id, sent_at: event.at, status: 'sent' });
        break;
      }
      case 'interview.chat_received':
        delivery.settle(event.payload.message_id, 'sent');
        break;
      case 'interview.completed':
        setHasEnded(true);
        break;
      case 'interview.error':
        setErrorMessage(event.payload.message);
        break;
      case 'interview.warning':
        if (event.payload.code === 'no_pause_left') {
          setIsPauseBusy(false);
          setTime((earlier) => earlier && { ...earlier, pauseLeftS: 0 });
          notify.warning('You have used all of your pause time.');
        }
        if (event.payload.code === 'chat_limit') {
          notify.warning('That was a lot of messages. Wait a moment, then send it again.');
          if (event.payload.message_id) delivery.settle(event.payload.message_id, 'failed');
        }
        break;
      case 'discussion.state_changed':
        setDiscussion(event.payload);
        break;
      case 'discussion.speaker_changed':
        // Someone else goes on, so the question to the candidate is over.
        setInvitedBy((earlier) => (earlier === event.payload.speaker_id ? earlier : null));
        break;
      case 'discussion.candidate_invited':
        setInvitedBy(event.payload.speaker_id);
        break;
      case 'discussion.mute_reminder':
        setMuteReminder(event.payload.reason === 'no_microphone' ? 'no_microphone' : 'muted');
        break;
      case 'discussion.completed':
        setInvitedBy(null);
        setMuteReminder(null);
        setAfterDiscussion(event.payload.next === 'interview' ? 'interview' : 'end');
        break;
    }
  });
  // Only a tip: it can be wrong, so it never stops anything. With the text as the ID, a repeated one is shown once.
  const onServerData = useEffectEvent((payload: Uint8Array) => {
    const text = readProctorWarning(payload)?.payload.text;
    if (text) notify.warning(text, text);
  });
  useEffect(() => {
    const onData = (payload: Uint8Array, from?: RemoteParticipant, _kind?: unknown, topic?: string) => {
      if (topic !== ROOM_TOPIC) return;
      // The server is not a person in the room, so its messages come without one.
      if (!from) onServerData(payload);
      else if (from.isAgent) onMessage(payload, from);
    };
    room.on(RoomEvent.DataReceived, onData);
    return () => {
      room.off(RoomEvent.DataReceived, onData);
      clearTimeout(questionTimer.current);
    };
  }, [room]);

  const introduce = useEffectEvent(() => {
    tell({ type: 'candidate.ready', payload: {} });
    tell({ type: 'candidate.visibility_changed', payload: { is_visible: !document.hidden || isExcused } });
  });
  // Messages do not reach a page that comes later, so it asks each new interviewer for the whole state. A new
  // interviewer can still be starting, so the page asks until it gets the answer.
  useEffect(() => {
    if (!isConnected || !interviewerSid) return;
    hasState.current = false;
    let tries = 0;
    const ask = () => {
      if (hasState.current || tries === MAX_READY) {
        clearInterval(timer);
        return;
      }
      tries += 1;
      introduce();
    };
    const timer = setInterval(ask, READY_EVERY_MS);
    ask();
    return () => clearInterval(timer);
  }, [isConnected, interviewerSid]);

  useEffect(() => {
    if (!isPauseBusy) return;
    const timer = setTimeout(() => setIsPauseBusy(false), ANSWER_MS);
    return () => clearTimeout(timer);
  }, [isPauseBusy]);

  return {
    time,
    question,
    pauseReason,
    isPauseBusy,
    recording,
    hasEnded,
    errorMessage,
    discussion,
    invitedBy,
    clearInvite: () => setInvitedBy(null),
    muteReminder,
    clearMuteReminder: () => setMuteReminder(null),
    afterDiscussion,
    clearError: () => setErrorMessage(null),
    tell,
    /** The page changes when the interviewers answer, not now. */
    askToPause: () => {
      setIsPauseBusy(true);
      tell({ type: 'candidate.pause_requested', payload: {} });
    },
    askToResume: () => {
      setIsPauseBusy(true);
      tell({ type: 'candidate.resume_requested', payload: {} });
    },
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
    sendMessage: (text: string) => {
      // The interviewers stop waiting for typing when the message arrives.
      typingSentAt.current = 0;
      return delivery.send(text, question?.question_id ?? null);
    },
    retryMessage: delivery.retry,
  };
}
