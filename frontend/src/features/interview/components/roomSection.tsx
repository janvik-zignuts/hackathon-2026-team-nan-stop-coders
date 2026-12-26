'use client';

import {
  RoomAudioRenderer,
  RoomContext,
  useAudioPlayback,
  useConnectionState,
  useRoomContext,
} from '@livekit/components-react';
import { ConnectionState, Room, type RoomOptions } from 'livekit-client';
import { useEffect, useEffectEvent, useRef, useState } from 'react';

import { ScreenCover } from '@/components/screenCover';
import { useLeaveLimit } from '@/lib/hooks/useLeaveLimit';
import { closeFullScreen, useFullScreen, useScreenLock } from '@/lib/hooks/useScreenLock';

import { useScanCheck } from '../api/hooks/useScanCheck';
import { requiresCamera, usesCamera } from '../cameraNeeds';
import { canShareScreen } from '../media/canShareScreen';
import { useMicrophoneSilence } from '../media/useMicrophoneSilence';
import { useWakeLock } from '../media/useWakeLock';
import { getDeviceNotice } from '../room/deviceNotice';
import { RoomProblem } from '../room/roomProblem';
import { useCaptions } from '../room/useCaptions';
import { useDeviceNotes } from '../room/useDeviceNotes';
import { useDiscussion } from '../room/useDiscussion';
import { useEnding } from '../room/useEnding';
import { useInterviewer } from '../room/useInterviewer';
import { useLasting } from '../room/useLasting';
import { useLeaveWarning } from '../room/useLeaveWarning';
import { usePublishedDevice } from '../room/usePublishedDevice';
import { useRoomConnection } from '../room/useRoomConnection';
import { useScreenShare } from '../room/useScreenShare';
import { useTimeUp } from '../room/useTimeUp';
import { useVoiceLevel } from '../room/useVoiceLevel';
import type {
  InterviewInfo,
  JoinDetails,
  MediaStore,
  RoomNotice,
  RoomPhase,
  RoomTime,
  RoomViewProps,
  SavedChatMessage,
} from '../types';
import { useBrowserEvents, type Note } from '../useBrowserEvents';
import { useChat } from '../useChat';
import { useInterviewEvents } from '../useInterviewEvents';
import { usePageAttention } from '../usePageAttention';
import { DiscussionNext } from './discussionNext';
import { DiscussionTimeUp } from './discussionTimeUp';
import { DiscussionView } from './discussionView';
import { RoomScan } from './roomScan';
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

const SCAN_ISSUES: Record<string, string> = {
  scan_device_detected: 'We saw a phone or another computer. Please put it away now.',
  scan_multiple_people: 'We saw another person. Please be alone in the room.',
};

/** What to change after the look around the room. The backend can add issues that this page does not know. */
const getScanText = (issues: string[]) =>
  issues.flatMap((issue) => SCAN_ISSUES[issue] ?? []).join(' ') ||
  'We noticed something in your room. Please make sure that you are alone and that your phone is away.';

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

  // One call has both parts. The attribute is gone while nobody is in the room, so the last part stays.
  const [lastStage, setLastStage] = useState(interviewer.stage);
  if (interviewer.stage && interviewer.stage !== lastStage) setLastStage(interviewer.stage);
  const isDiscussion = lastStage ? lastStage === 'discussion' : Boolean(info.discussion);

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
  // Without a video recording or camera checks nobody would see the camera, so it stays out of the room.
  const hasCamera = usesCamera(info);
  const camera = usePublishedDevice({ room, media, kind: 'camera', isNeeded: hasCamera, isConnected });
  useDeviceNotes('microphone', microphone.issue, note);
  useDeviceNotes('camera', hasCamera ? camera.issue : null, note);

  const isAsking = microphone.status === 'asking' || camera.status === 'asking';
  usePageAttention({ tell, note, isSharing, isChoosing: screen.isChoosing, isAsking });

  const [hasMetInterviewer, setHasMetInterviewer] = useState(false);
  if (interviewer.name && !hasMetInterviewer) setHasMetInterviewer(true);

  const getPhase = (): RoomPhase => {
    if (isOver) return 'ending';
    if (!isConnected) return connection.hasConnected ? 'reconnecting' : 'connecting';
    if (!interviewer.name) return hasMetInterviewer ? 'interviewer_lost' : 'waiting';
    return isPaused ? 'paused' : 'live';
  };
  const phase = getPhase();

  const isTableOn = isDiscussion && phase === 'live';
  const table = useDiscussion({ room, info, events, interviewer, microphone, isOn: isTableOn });
  const [hasSeenNext, setHasSeenNext] = useState(false);

  const errorMessage = interviewer.error ?? events.errorMessage;
  const hasProblem = connection.problem !== null || Boolean(errorMessage);
  // In older calls an interview follows, and the interviewers move on to it by themselves.
  const isTimeUp = useTimeUp({
    id: details.session_id,
    time: time && time.discussionLeftS !== null ? { leftS: time.discussionLeftS, syncedAt: time.syncedAt } : null,
    isOn: isTableOn && !table.discussion.hasInterviewNext,
    isHeld: isOver || hasProblem,
    onOverdue: ending.leave,
  });
  // To share a screen, people have to leave this page. In a pause there is nothing to hide.
  const mustStay = !isSharing && !screen.isChoosing && !isPaused && !isOver && !isTimeUp && !hasProblem;
  const lock = useScreenLock({ isOn: mustStay, isAsking });
  useFullScreenNotes({ mustStay, isSharing, note });
  const {
    count: leaves,
    isOverLimit,
    warning,
  } = useLeaveLimit({
    id: details.session_id,
    // Only while an interviewer is there. Nobody misses a question by looking away from an empty room.
    isOn: mustStay && phase === 'live',
    isAsking,
    onLimit: ending.leave,
  });
  // The interview must not go on when it could not be ended.
  const isStuck = isOverLimit && ending.hasFailed && !isOver;
  const hasWarning = warning.isOpen && !isOver && !isTimeUp;
  useWakeLock(connection.hasConnected && !hasEnded);
  useLeaveWarning(isConnected && !isOver);

  // The interviewer waits for the look around the room. The server decides when that is over.
  const scan = details.scan ?? null;
  const scanCheck = useScanCheck({ sessionId: details.session_id, scan, isOn: connection.hasConnected && !isOver });
  const isScanOpen =
    scan !== null && !scanCheck.data?.is_interviewer_sent && !hasMetInterviewer && !interviewer.name && !isOver;

  const isLongWait = useLasting(phase === 'waiting' && !isScanOpen, LONG_WAIT_MS);
  const isLongReturn = useLasting(phase === 'interviewer_lost', LONG_RETURN_MS);
  const isSilent = useMicrophoneSilence(
    media,
    phase === 'live' && microphone.isOn && interviewer.activity === 'listening',
  );

  if (!isOver && !isStuck && hasProblem) {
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
        text: 'We could not end your call, so it is still open. Check your connection and try again.',
        action: { label: 'Try again', onClick: ending.leave },
      },
      // Stays after the warning of the first time is closed.
      leaves > 0 && {
        id: 'left',
        tone: 'warning',
        text: `Times you left the call: ${leaves}. If you leave again, it is submitted and you cannot come back.`,
      },
      isConnected &&
        !canPlayAudio && {
          id: 'sound',
          tone: 'danger',
          text: `Your browser blocks the sound, so you cannot hear ${isDiscussion ? 'the others' : 'your interviewers'}.`,
          action: { label: 'Turn the sound on', onClick: () => void startAudio().catch(() => undefined) },
        },
      getDeviceNotice('microphone', microphone) ??
        (table.isUnheard && {
          id: 'microphone',
          tone: 'danger',
          text: 'The others cannot hear you: your microphone is not in the call.',
          action: { label: 'Reconnect the microphone', onClick: table.reconnect },
        }),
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
      isScanOpen &&
        scanCheck.isError && {
          id: 'scan',
          tone: 'warning',
          text: 'We cannot reach the call right now. Stay on this page. We keep trying.',
        },
      phase === 'waiting' &&
        scanCheck.data?.result?.status === 'issues_found' && {
          id: 'scan-result',
          tone: 'warning',
          text: getScanText(scanCheck.data.result.issues),
        },
      isConnected && rejoinError !== null && { id: 'rejoin', tone: 'danger', text: rejoinError },
    ];
    return notices.filter((notice) => notice !== null && notice !== false);
  };

  const isLocked = lock !== null || isStuck || hasWarning || isTimeUp;
  const view: RoomViewProps = {
    info,
    isLocked,
    phase,
    leadName: interviewer.name,
    activity: interviewer.activity,
    readVoiceLevel,
    time: time && holdTime(time, connection.lostAt),
    isRecording: (interviewer.recording ?? events.recording) === 'active',
    question: events.question,
    notices: isOver ? [] : getNotices(),
    microphone: { isOn: microphone.isOn, isBusy: microphone.isBusy, onToggle: microphone.toggle },
    camera: hasCamera
      ? {
          isOn: camera.isOn,
          isBusy: camera.isBusy,
          onToggle: camera.toggle,
          isRequired: requiresCamera(info),
          track: camera.isOn && camera.track?.kind === 'video' ? camera.track : null,
        }
      : undefined,
    sharing: canShareScreen()
      ? { isOn: isSharing, isBusy: screen.isChoosing, onToggle: screen.toggle, track: screen.track }
      : undefined,
    captions,
    chat: {
      messages: chat.messages,
      draft,
      onDraft: setDraft,
      canSend: phase === 'live',
      onSend: events.sendMessage,
      onRetry: (id) => {
        if (phase === 'live') events.retryMessage(id);
      },
      onTyping: events.setTyping,
      onPasteRefused: () => note('paste'),
    },
    pause: {
      reason: isPaused ? events.pauseReason : null,
      isBusy: events.isPauseBusy,
      onResume: events.askToResume,
      onPause: events.askToPause,
    },
    onLeave: ending.leave,
  };

  return (
    <ScreenCover
      reason={lock}
      kind="interview"
      warning={{ ...warning, isOpen: hasWarning }}
      handIn={isStuck ? { isFailed: true, onRetry: ending.leave } : null}
    >
      {isScanOpen ? (
        <RoomScan
          info={info}
          scan={scan}
          isScanning={scanCheck.data?.is_scanning ?? false}
          isReconnecting={phase === 'reconnecting'}
          track={view.camera?.track ?? null}
          notices={view.notices}
        />
      ) : isDiscussion ? (
        <DiscussionView {...view} discussion={table.discussion} readOwnLevel={media.readLevel} />
      ) : (
        <RoomView {...view} />
      )}
      <DiscussionNext
        info={info}
        isOpen={events.afterDiscussion === 'interview' && !hasSeenNext && !isLocked && !isPaused && !isOver}
        hasStarted={!isDiscussion}
        isMicrophoneOn={microphone.isOn}
        onClose={() => setHasSeenNext(true)}
      />
      <DiscussionTimeUp
        info={info}
        isOpen={isTimeUp && !isStuck}
        isMicrophoneOn={microphone.isOn}
        hasFailed={ending.hasFailed}
        onRetry={ending.leave}
      />
    </ScreenCover>
  );
}

type FullScreenNotesOptions = { mustStay: boolean; isSharing: boolean; note: Note };

/** Notes when the candidate closes full screen, and closes it for them when they share a screen. */
function useFullScreenNotes({ mustStay, isSharing, note }: FullScreenNotesOptions) {
  const isFullScreen = useFullScreen();
  const wasFullScreen = useRef(isFullScreen);
  const noteLeft = useEffectEvent(() => {
    if (mustStay) note('fullscreen_left');
  });
  useEffect(() => {
    if (wasFullScreen.current && isFullScreen === false) noteLeft();
    wasFullScreen.current = isFullScreen;
  }, [isFullScreen]);

  // Full screen holds the keys that open other windows, and those are what they want to show.
  useEffect(() => {
    if (isSharing) void closeFullScreen();
  }, [isSharing]);
}

/** The interviewers stop the clock while the candidate is away. */
function holdTime(time: RoomTime, lostAt: number | null): RoomTime {
  if (lostAt === null || time.isPaused) return time;
  const passed = Math.max(0, lostAt - time.syncedAt) / 1000;
  const { leftS, discussionLeftS } = time;
  return {
    ...time,
    leftS: leftS - passed,
    discussionLeftS: discussionLeftS === null ? null : discussionLeftS - passed,
    isPaused: true,
  };
}
