'use client';

import {
  RoomAudioRenderer,
  RoomContext,
  useAudioPlayback,
  useConnectionState,
  useRoomContext,
} from '@livekit/components-react';
import { ConnectionState, Room, type RoomOptions } from 'livekit-client';
import { useState } from 'react';

import { canShareScreen } from '../media/canShareScreen';
import { useMicrophoneSilence } from '../media/useMicrophoneSilence';
import { useWakeLock } from '../media/useWakeLock';
import { getDeviceNotice } from '../room/deviceNotice';
import { RoomProblem } from '../room/roomProblem';
import { useCaptions } from '../room/useCaptions';
import { useDeviceNotes } from '../room/useDeviceNotes';
import { useEnding } from '../room/useEnding';
import { useInterviewer } from '../room/useInterviewer';
import { useLasting } from '../room/useLasting';
import { useLeaveWarning } from '../room/useLeaveWarning';
import { usePublishedDevice } from '../room/usePublishedDevice';
import { useRoomConnection } from '../room/useRoomConnection';
import { useScreenShare } from '../room/useScreenShare';
import { useVoiceLevel } from '../room/useVoiceLevel';
import type {
  InterviewInfo,
  JoinDetails,
  MediaStore,
  RoomNotice,
  RoomPhase,
  RoomTime,
  SavedChatMessage,
} from '../types';
import { useBrowserEvents } from '../useBrowserEvents';
import { useChat } from '../useChat';
import { useInterviewEvents } from '../useInterviewEvents';
import { usePageAttention } from '../usePageAttention';
import { RoomView } from './roomView';

/** The interviewers normally join within seconds. After this, offer to try again. */
const LONG_WAIT_MS = 25_000;
/** The server sends another interviewer within about a minute. */
const LONG_RETURN_MS = 90_000;

const ROOM_OPTIONS: Partial<RoomOptions> = {
  dynacast: true,
  // The microphone and the camera belong to the media store. `useScreenShare` stops the screen itself.
  stopLocalTrackOnUnpublish: false,
  // LiveKit would leave the room before the browser asks "Leave site?", also for those who stay.
  // `useRoomConnection` leaves when the page really goes.
  disconnectOnPageLeave: false,
};

type RoomSectionProps = {
  info: InterviewInfo;
  details: JoinDetails;
  media: MediaStore;
  history: SavedChatMessage[];
  /** Asks for a new token for the same room. */
  onRejoin: () => void;
  isRejoining: boolean;
  rejoinError: string | null;
  onEnded: () => void;
};

/** The call. One room serves every token, so joining again loses nothing on the page. */
export function RoomSection(props: RoomSectionProps) {
  const [room] = useState(() => new Room(ROOM_OPTIONS));
  return (
    <RoomContext.Provider value={room}>
      <RoomAudioRenderer />
      <Call {...props} />
    </RoomContext.Provider>
  );
}

/** LiveKit's track state and the interviewers' attributes are the truth, never a message. */
function Call({ info, details, media, history, onRejoin, isRejoining, rejoinError, onEnded }: RoomSectionProps) {
  const room = useRoomContext();
  const isConnected = useConnectionState() === ConnectionState.Connected;
  const note = useBrowserEvents();
  const chat = useChat(history);
  const [draft, setDraft] = useState('');
  const captions = useCaptions(room);
  const interviewer = useInterviewer();
  const readVoiceLevel = useVoiceLevel(interviewer.voice);
  const { canPlayAudio, startAudio } = useAudioPlayback();

  const screen = useScreenShare({ room, isConnected, note });
  const isSharing = screen.track !== null;
  const events = useInterviewEvents({
    room,
    sessionId: details.session_id,
    chat,
    isConnected,
    interviewerSid: interviewer.sid,
    isExcused: isSharing || screen.isChoosing,
  });
  const { time, tell } = events;
  const isPaused = time?.isPaused ?? false;

  const hasEnded = interviewer.hasEnded || events.hasEnded;
  const ending = useEnding({ hasEnded, requestEnd: events.requestEnd, onEnded });
  const isOver = ending.isEnding || hasEnded;
  const connection = useRoomConnection({
    room,
    details,
    isOver,
    isRejoining,
    onRejoin,
    onRoomClosed: ending.finish,
    note,
  });

  // Nobody listens during a pause, and nothing they say goes into the recording.
  const microphone = usePublishedDevice({
    room,
    media,
    kind: 'microphone',
    isNeeded: true,
    isConnected,
    isHeld: isPaused,
  });
  // Without a video recording nobody would see the camera, so it stays out of the room.
  const hasCamera = info.recording_mode === 'video';
  const camera = usePublishedDevice({ room, media, kind: 'camera', isNeeded: hasCamera, isConnected });
  useDeviceNotes('microphone', microphone.issue, note);
  useDeviceNotes('camera', hasCamera ? camera.issue : null, note);

  usePageAttention({
    tell,
    note,
    isSharing,
    isChoosing: screen.isChoosing,
    isAsking: microphone.status === 'asking' || camera.status === 'asking',
  });
  useWakeLock(connection.hasConnected && !hasEnded);
  useLeaveWarning(isConnected && !isOver);

  const [hasMetInterviewer, setHasMetInterviewer] = useState(false);
  if (interviewer.name && !hasMetInterviewer) setHasMetInterviewer(true);

  const getPhase = (): RoomPhase => {
    if (isOver) return 'ending';
    if (!isConnected) return connection.hasConnected ? 'reconnecting' : 'connecting';
    if (!interviewer.name) return hasMetInterviewer ? 'interviewer_lost' : 'waiting';
    return isPaused ? 'paused' : 'live';
  };
  const phase = getPhase();

  const isLongWait = useLasting(phase === 'waiting', LONG_WAIT_MS);
  const isLongReturn = useLasting(phase === 'interviewer_lost', LONG_RETURN_MS);
  const isSilent = useMicrophoneSilence(
    media,
    phase === 'live' && microphone.isOn && interviewer.activity === 'listening',
  );

  const errorMessage = interviewer.error ?? events.errorMessage;
  if (!isOver && (connection.problem || errorMessage)) {
    return (
      <RoomProblem
        text={errorMessage}
        isReplaced={connection.problem === 'replaced'}
        lostAt={connection.lostAt}
        isRejoining={isRejoining}
        rejoinError={rejoinError}
        onRejoin={() => {
          events.clearError();
          onRejoin();
        }}
      />
    );
  }

  const getNotices = (): RoomNotice[] => {
    const notices: (RoomNotice | null | false)[] = [
      ending.hasFailed && {
        id: 'end',
        tone: 'danger',
        text: 'We could not end your interview, so it is still open. Check your connection and try again.',
        action: { label: 'Try again', onClick: ending.leave },
      },
      isConnected &&
        !canPlayAudio && {
          id: 'sound',
          tone: 'danger',
          text: 'Your browser blocks the sound, so you cannot hear your interviewers.',
          action: { label: 'Turn the sound on', onClick: () => void startAudio().catch(() => undefined) },
        },
      getDeviceNotice('microphone', microphone),
      isSilent &&
        microphone.isOn && {
          id: 'silence',
          tone: 'warning',
          text: 'We cannot hear anything from your microphone.',
          action: { label: 'Reconnect the microphone', onClick: microphone.retry },
        },
      hasCamera && getDeviceNotice('camera', camera),
      (isLongWait || isLongReturn) && {
        id: 'interviewer',
        tone: 'warning',
        text: 'This takes longer than usual. You can wait, or try to connect again.',
        action: { label: 'Try again', onClick: onRejoin, isBusy: isRejoining },
      },
      isConnected && rejoinError !== null && { id: 'rejoin', tone: 'danger', text: rejoinError },
    ];
    return notices.filter((notice) => notice !== null && notice !== false);
  };

  return (
    <RoomView
      info={info}
      phase={phase}
      leadName={interviewer.name}
      activity={interviewer.activity}
      readVoiceLevel={readVoiceLevel}
      time={time && holdTime(time, connection.lostAt)}
      isRecording={(interviewer.recording ?? events.recording) === 'active'}
      question={events.question}
      notices={isOver ? [] : getNotices()}
      microphone={{ isOn: microphone.isOn, isBusy: microphone.isBusy, onToggle: microphone.toggle }}
      camera={
        hasCamera
          ? {
              isOn: camera.isOn,
              isBusy: camera.isBusy,
              onToggle: camera.toggle,
              track: camera.isOn && camera.track?.kind === 'video' ? camera.track : null,
            }
          : undefined
      }
      sharing={
        canShareScreen()
          ? { isOn: isSharing, isBusy: screen.isChoosing, onToggle: screen.toggle, track: screen.track }
          : undefined
      }
      captions={captions}
      chat={{
        messages: chat.messages,
        draft,
        onDraft: setDraft,
        canSend: phase === 'live',
        onSend: events.sendMessage,
        onRetry: (id) => {
          if (phase === 'live') events.retryMessage(id);
        },
        onTyping: events.setTyping,
      }}
      pause={{
        reason: isPaused ? events.pauseReason : null,
        // The interviewers refuse a pause when less than a second is left.
        canPause: (time?.pauseLeftS ?? 0) >= 1,
        isBusy: events.isPauseBusy,
        onPause: events.askToPause,
        onResume: events.askToResume,
      }}
      onLeave={ending.leave}
    />
  );
}

/** The interviewers stop the clock while the candidate is away. */
function holdTime(time: RoomTime, lostAt: number | null): RoomTime {
  if (lostAt === null || time.isPaused) return time;
  return { ...time, leftS: time.leftS - Math.max(0, lostAt - time.syncedAt) / 1000, isPaused: true };
}
