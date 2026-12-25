'use client';

import {
  LiveKitRoom,
  RoomAudioRenderer,
  useAudioPlayback,
  useConnectionState,
  useLocalParticipant,
  useTrackToggle,
  useTranscriptions,
  useVoiceAssistant,
} from '@livekit/components-react';
import {
  ConnectionError,
  ConnectionState,
  DisconnectReason,
  MediaDeviceFailure,
  Track,
  type LocalTrack,
  type RoomOptions,
} from 'livekit-client';
import { CircleAlertIcon, LoaderCircleIcon, PauseIcon, UnplugIcon, Volume2Icon } from 'lucide-react';
import { useCallback, useEffect, useEffectEvent, useMemo, useRef, useState } from 'react';

import { ConfirmDialog } from '@/components/confirmDialog';
import { Logo } from '@/components/logo';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { useEndInterview } from '../api/hooks/useEndInterview';
import { formatDuration } from '../format';
import type { Devices, InterviewInfo, JoinDetails, RoomTime, SavedChatMessage } from '../types';
import { useBrowserEvents } from '../useBrowserEvents';
import { useChat, type Chat } from '../useChat';
import { useClock } from '../useClock';
import { useInterviewEvents } from '../useInterviewEvents';
import { usePageAttention } from '../usePageAttention';
import { ChatPanel } from './chatPanel';
import { MessageScreen } from './messageScreen';
import { RoomControls } from './roomControls';
import { RoomStage } from './roomStage';
import { TrackVideo } from './trackVideo';

/** The interviewers normally join within seconds. After this, offer to try again. */
const LONG_WAIT_S = 45;
/** Time for the interviewers to say goodbye before the server ends the interview itself. */
const GOODBYE_MS = 12_000;
/** Shorter than the two seconds after which the interviewers close the room. */
const AFTER_END_MS = 1500;
const MAX_CAPTIONS = 30;

const ROOM_OPTIONS: RoomOptions = { dynacast: true };
const SCREEN_OPTIONS = { audio: false, selfBrowserSurface: 'exclude' } as const;

const PROBLEMS: Record<MediaDeviceFailure, string> = {
  [MediaDeviceFailure.PermissionDenied]:
    'Your browser blocks it. Allow it beside the web address, then turn it on again.',
  [MediaDeviceFailure.NotFound]: 'It is not connected. Plug it in, then turn it on again.',
  [MediaDeviceFailure.DeviceInUse]: 'Another app uses it. Close that app, then turn it on again.',
  [MediaDeviceFailure.Other]: 'It could not be turned on. Try again.',
};
type Problems = Partial<Record<MediaDeviceKind, string>>;

const canShareScreen = () => typeof navigator.mediaDevices?.getDisplayMedia === 'function';
// `onMediaDeviceFailure` of the room shows the reason.
const ignore = () => undefined;

type RoomSectionProps = {
  info: InterviewInfo;
  details: JoinDetails;
  devices: Devices;
  history: SavedChatMessage[];
  /** Asks for a new token for the same room. */
  onRejoin: () => void;
  isRejoining: boolean;
  onEnded: () => void;
};

/** Connects to the room. What must outlive a lost connection is kept here, and the rest in `Call`. */
export function RoomSection({ info, details, devices, history, onRejoin, isRejoining, onEnded }: RoomSectionProps) {
  const note = useBrowserEvents();
  const chat = useChat(history);
  const [draft, setDraft] = useState('');
  const [problems, setProblems] = useState<Problems>({});
  // Belongs to one token, so a new one starts without it.
  const [lost, setLost] = useState<{ token: string; isReplaced: boolean } | null>(null);
  const [isEnding, setIsEnding] = useState(false);
  const { token } = details;

  const audio = useMemo(() => ({ deviceId: devices.microphoneId }), [devices.microphoneId]);
  // Without a video recording nobody would see the camera, so it stays off.
  const hasCamera = info.recording_mode === 'video';
  const video = useMemo(
    () => hasCamera && { deviceId: devices.cameraId, resolution: { width: 640, height: 360, frameRate: 24 } },
    [hasCamera, devices.cameraId],
  );

  const showProblem = (failure?: MediaDeviceFailure, kind?: MediaDeviceKind) => {
    if (!kind) {
      // Closing the browser's own window for screens is a choice and not a problem.
      const isCancelled = failure === MediaDeviceFailure.PermissionDenied;
      notify.warning(isCancelled ? 'Your screen is not shared.' : 'Your screen could not be shared. Please try again.');
      return;
    }
    setProblems((earlier) => ({ ...earlier, [kind]: PROBLEMS[failure ?? MediaDeviceFailure.Other] }));
    if (failure === MediaDeviceFailure.NotFound) note('device_removed');
    else note(kind === 'videoinput' ? 'camera_blocked' : 'microphone_blocked');
  };

  const onDisconnected = (reason?: DisconnectReason) => {
    if (isEnding) onEnded();
    else setLost({ token, isReplaced: reason === DisconnectReason.DUPLICATE_IDENTITY });
  };
  // A blocked microphone also ends up here, and `showProblem` has already shown it.
  const onError = useCallback(
    (error: Error) => {
      if (error instanceof ConnectionError) setLost({ token, isReplaced: false });
    },
    [token],
  );

  if (lost?.token === token) {
    return <ConnectionProblem isReplaced={lost.isReplaced} isRejoining={isRejoining} onRejoin={onRejoin} />;
  }
  return (
    <LiveKitRoom
      key={token}
      serverUrl={details.url}
      token={token}
      options={ROOM_OPTIONS}
      audio={audio}
      video={video}
      onDisconnected={onDisconnected}
      onError={onError}
      onMediaDeviceFailure={showProblem}
    >
      <RoomAudioRenderer />
      <Call
        info={info}
        sessionId={details.session_id}
        chat={chat}
        draft={draft}
        onDraft={setDraft}
        problems={problems}
        note={note}
        isRejoining={isRejoining}
        onRejoin={onRejoin}
        isEnding={isEnding}
        onEnding={() => setIsEnding(true)}
        onEnded={onEnded}
      />
    </LiveKitRoom>
  );
}

type CallProps = {
  info: InterviewInfo;
  sessionId: string;
  chat: Chat;
  draft: string;
  onDraft: (text: string) => void;
  problems: Problems;
  note: ReturnType<typeof useBrowserEvents>;
  isRejoining: boolean;
  onRejoin: () => void;
  isEnding: boolean;
  onEnding: () => void;
  onEnded: () => void;
};

/** The call itself. LiveKit's track state and the interviewers' attributes are the truth, never a message. */
function Call({ info, sessionId, chat, note, isEnding, onEnding, onEnded, onRejoin, ...props }: CallProps) {
  const endInterview = useEndInterview();
  const events = useInterviewEvents(sessionId, chat);
  const { time, question, tell } = events;
  const connection = useConnectionState();
  const { state: activity, agentAttributes } = useVoiceAssistant();
  const { localParticipant, cameraTrack } = useLocalParticipant();
  const microphone = useTrackToggle({ source: Track.Source.Microphone, onDeviceError: ignore });
  const camera = useTrackToggle({ source: Track.Source.Camera, onDeviceError: ignore });
  const sharing = useTrackToggle({
    source: Track.Source.ScreenShare,
    captureOptions: SCREEN_OPTIONS,
    onDeviceError: ignore,
  });
  const [hasCaptions, setHasCaptions] = useState(false);
  const [isChatOpen, setIsChatOpen] = useState(false);
  const [seenMessages, setSeenMessages] = useState(chat.messages.length);
  const [isLeaving, setIsLeaving] = useState(false);
  const isChoosingScreen = useRef(false);

  const speakerName = agentAttributes?.['verviq.display_name'] ?? null;
  const isRecording = agentAttributes?.['verviq.recording'] === 'active';
  const hasEnded = Boolean(agentAttributes?.['verviq.ended']);
  const isConnected = connection === ConnectionState.Connected;
  const isPaused = time?.isPaused ?? false;
  const isSharing = sharing.enabled;

  usePageAttention({
    onHidden: () => {
      tell({ type: 'candidate.visibility_changed', payload: { is_visible: false } });
      note('page_hidden', { isSharing });
    },
    onVisible: (seconds) => {
      tell({ type: 'candidate.visibility_changed', payload: { is_visible: true } });
      note('page_visible', { seconds, isSharing });
    },
    onBlurred: () => {
      // The browser's own window for choosing a screen takes the focus too.
      if (!isChoosingScreen.current) note('window_blurred', { isSharing });
    },
  });

  const wasReconnecting = useRef(false);
  useEffect(() => {
    const isReconnecting = connection === ConnectionState.Reconnecting;
    if (isReconnecting !== wasReconnecting.current) note(isReconnecting ? 'connection_lost' : 'connection_back');
    wasReconnecting.current = isReconnecting;
  }, [connection, note]);

  // Nobody listens during a pause, and nothing they say goes into the recording.
  const wasMicrophoneOn = useRef(false);
  useEffect(() => {
    if (isPaused) wasMicrophoneOn.current = localParticipant.isMicrophoneEnabled;
    else if (!wasMicrophoneOn.current) return;
    void localParticipant.setMicrophoneEnabled(!isPaused).catch(ignore);
  }, [isPaused, localParticipant]);

  const finish = useEffectEvent(onEnded);
  useEffect(() => {
    if (!hasEnded) return;
    const timer = setTimeout(finish, AFTER_END_MS);
    return () => clearTimeout(timer);
  }, [hasEnded]);

  // The interviewers save the last answer and say goodbye. When they do not react, the server ends it.
  const endOnServer = useEffectEvent(() => endInterview.mutate(undefined, { onSettled: onEnded }));
  useEffect(() => {
    if (!isEnding || hasEnded) return;
    const timer = setTimeout(endOnServer, GOODBYE_MS);
    return () => clearTimeout(timer);
  }, [isEnding, hasEnded]);

  const leave = async () => {
    setIsLeaving(false);
    onEnding();
    if (!(await events.requestEnd())) endInterview.mutate(undefined, { onSettled: onEnded });
  };

  const toggleSharing = async () => {
    isChoosingScreen.current = true;
    await sharing.toggle();
    isChoosingScreen.current = false;
  };

  const openChat = (isOpen: boolean) => {
    setIsChatOpen(isOpen);
    setSeenMessages(chat.messages.length);
  };
  const unread = isChatOpen ? 0 : chat.messages.slice(seenMessages).filter(({ sender }) => sender === 'agent').length;

  return (
    <div className="flex min-h-dvh flex-col lg:h-dvh">
      <RoomHeader isRecording={isRecording} time={time} />
      <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
        <main className="flex min-w-0 flex-1 flex-col gap-5 overflow-y-auto px-5 py-6 sm:px-8" data-lenis-prevent>
          <h1 className="sr-only">Interview for {info.job_title}</h1>
          {events.errorMessage ? (
            <ConnectionProblem text={events.errorMessage} isRejoining={props.isRejoining} onRejoin={onRejoin} />
          ) : isEnding || hasEnded ? (
            <MessageScreen
              role="status"
              isWaiting
              icon={<LoaderCircleIcon className="animate-spin motion-reduce:animate-none" />}
              title="Finishing your interview…"
              text="Your interviewers say goodbye and your last answer is saved."
            />
          ) : isPaused && time ? (
            <PauseScreen
              time={time}
              isRecording={isRecording}
              isConnected={isConnected}
              onResume={() => tell({ type: 'candidate.resume_requested', payload: {} })}
            />
          ) : (
            <>
              <div className="flex flex-col gap-3 empty:hidden">
                {connection === ConnectionState.Reconnecting && (
                  <p role="status" className="rounded-lg bg-warning px-4 py-3 font-bold text-warning-foreground">
                    Your connection dropped. We are connecting you again…
                  </p>
                )}
                {connection !== ConnectionState.Reconnecting && !speakerName && (
                  <WaitingForInterviewer onRejoin={onRejoin} />
                )}
                <SoundBlocked />
                {!microphone.enabled && props.problems.audioinput && (
                  <DeviceProblem name="Microphone" text={props.problems.audioinput} />
                )}
                {!camera.enabled && props.problems.videoinput && (
                  <DeviceProblem name="Camera" text={props.problems.videoinput} />
                )}
              </div>
              <RoomStage
                interviewers={info.interviewers}
                speakerName={speakerName}
                activity={activity}
                isMicrophoneOn={microphone.enabled}
              />
              {question && (
                <section aria-label="Current question" className="rounded-xl bg-muted p-5">
                  {/* No total: follow-up questions change it. */}
                  <p className="text-sm font-bold text-muted-foreground">Question {question.number}</p>
                  <p className="text-lg whitespace-pre-wrap">{question.text}</p>
                </section>
              )}
              <div className="flex flex-wrap gap-4">
                {camera.enabled && cameraTrack?.track && (
                  <figure className="w-52">
                    <TrackVideo
                      track={cameraTrack.track as LocalTrack}
                      aria-label="Your camera"
                      className="aspect-video w-full -scale-x-100 rounded-lg bg-foreground object-cover"
                    />
                    <figcaption className="mt-1 text-sm font-bold">You</figcaption>
                  </figure>
                )}
                {isSharing && sharing.track?.track && (
                  <figure className="w-80 max-w-full">
                    <TrackVideo
                      track={sharing.track.track}
                      aria-label="Your shared screen"
                      className="aspect-video w-full rounded-lg border bg-foreground object-contain"
                    />
                    <figcaption className="mt-1 text-sm font-bold">You are sharing your screen</figcaption>
                  </figure>
                )}
              </div>
              {hasCaptions && <Captions />}
            </>
          )}
        </main>
        {isChatOpen && (
          <ChatPanel
            messages={chat.messages}
            draft={props.draft}
            onDraft={props.onDraft}
            canSend={isConnected && !isPaused && !isEnding && speakerName !== null}
            onSend={events.sendMessage}
            onRetry={events.retryMessage}
            onTyping={events.setTyping}
            onClose={() => openChat(false)}
          />
        )}
      </div>
      <RoomControls
        isDisabled={!isConnected || isPaused || isEnding}
        isMicrophoneOn={microphone.enabled}
        onMicrophone={() => void microphone.toggle()}
        camera={
          info.recording_mode === 'video' ? { isOn: camera.enabled, onToggle: () => void camera.toggle() } : undefined
        }
        sharing={canShareScreen() ? { isOn: isSharing, onToggle: () => void toggleSharing() } : undefined}
        hasCaptions={hasCaptions}
        onCaptions={() => setHasCaptions(!hasCaptions)}
        isChatOpen={isChatOpen}
        unread={unread}
        onChat={() => openChat(!isChatOpen)}
        onPause={() => tell({ type: 'candidate.pause_requested', payload: {} })}
        onLeave={() => setIsLeaving(true)}
      />
      <ConfirmDialog
        open={isLeaving}
        onOpenChange={setIsLeaving}
        title="End the interview?"
        description="Your answers so far are handed in, and you cannot come back. If you only need a moment, use Pause."
        cancelLabel="Stay"
        confirmLabel="End the interview"
        onConfirm={() => void leave()}
      />
    </div>
  );
}

function RoomHeader({ isRecording, time }: { isRecording: boolean; time: RoomTime | null }) {
  return (
    <header className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-b px-5 py-3 sm:px-8">
      <Logo />
      <div className="flex items-center gap-5 font-bold">
        {isRecording && (
          <span className="flex items-center gap-2">
            <span aria-hidden className="size-3 rounded-full bg-destructive" />
            Recording
          </span>
        )}
        {time && <TimeLeft time={time} />}
      </div>
    </header>
  );
}

function TimeLeft({ time }: { time: RoomTime }) {
  const now = useClock();
  const passed = time.isPaused ? 0 : Math.max(0, now - time.syncedAt) / 1000;
  return (
    <span role="timer" className="tabular-nums">
      {formatDuration(time.leftS - passed)} left
    </span>
  );
}

type PauseScreenProps = { time: RoomTime; isRecording: boolean; isConnected: boolean; onResume: () => void };

function PauseScreen({ time, isRecording, isConnected, onResume }: PauseScreenProps) {
  const now = useClock();
  const leftS = time.pauseLeftS - Math.max(0, now - time.syncedAt) / 1000;
  return (
    <MessageScreen
      role="status"
      icon={<PauseIcon />}
      title="Your interview is paused"
      text="The time stands still and your microphone is off. Come back when you are ready."
    >
      <p className="font-bold tabular-nums">Pause time left: {formatDuration(leftS)}</p>
      <p className="text-muted-foreground">
        The interview ends when your pause time is used up.
        {isRecording && ' The recording goes on during a pause.'}
      </p>
      <Button type="button" size="lg" disabled={!isConnected} onClick={onResume}>
        Go on with the interview
      </Button>
    </MessageScreen>
  );
}

type ConnectionProblemProps = { text?: string; isReplaced?: boolean; isRejoining: boolean; onRejoin: () => void };

function ConnectionProblem({ text, isReplaced = false, isRejoining, onRejoin }: ConnectionProblemProps) {
  return (
    <MessageScreen
      role="alert"
      icon={<UnplugIcon />}
      title={isReplaced ? 'The interview is open in another tab' : 'The call was interrupted'}
      text={
        text ??
        (isReplaced
          ? 'Go on in the other tab, or take the interview back to this one.'
          : 'Your answers so far are kept. Check your connection and join again soon.')
      }
    >
      <Button type="button" size="lg" disabled={isRejoining} aria-busy={isRejoining} onClick={onRejoin}>
        {isRejoining ? 'Joining…' : isReplaced ? 'Use this tab' : 'Join again'}
      </Button>
    </MessageScreen>
  );
}

function SoundBlocked() {
  const { canPlayAudio, startAudio } = useAudioPlayback();
  if (canPlayAudio) return null;
  return (
    <div
      role="alert"
      className="flex flex-wrap items-center gap-3 rounded-lg bg-warning px-4 py-3 text-warning-foreground"
    >
      <p className="font-bold">Your browser blocks the sound.</p>
      <Button type="button" onClick={() => void startAudio()}>
        <Volume2Icon aria-hidden />
        Turn the sound on
      </Button>
    </div>
  );
}

function DeviceProblem({ name, text }: { name: string; text: string }) {
  return (
    <Alert variant="destructive">
      <CircleAlertIcon aria-hidden />
      <AlertDescription>
        {name}: {text}
      </AlertDescription>
    </Alert>
  );
}

function WaitingForInterviewer({ onRejoin }: { onRejoin: () => void }) {
  const [startedAt] = useState(() => Date.now());
  const isLong = useClock() - startedAt > LONG_WAIT_S * 1000;
  return (
    <div role="status" className="flex flex-wrap items-center gap-3 rounded-lg bg-muted px-4 py-3">
      <LoaderCircleIcon aria-hidden className="size-5 animate-spin motion-reduce:animate-none" />
      <p>{isLong ? 'This takes longer than usual.' : 'Your interviewers are joining…'}</p>
      {isLong && (
        <Button type="button" variant="outline" onClick={onRejoin}>
          Try again
        </Button>
      )}
    </div>
  );
}

function Captions() {
  const { localParticipant } = useLocalParticipant();
  const captions = useTranscriptions().slice(-MAX_CAPTIONS);
  const end = useRef<HTMLLIElement>(null);
  const last = captions.at(-1)?.text;
  useEffect(() => end.current?.scrollIntoView({ block: 'nearest' }), [last]);
  return (
    // Not a live region: the voices already say it.
    <section aria-label="Captions" className="rounded-xl border">
      <ol className="flex max-h-48 flex-col gap-2 overflow-y-auto p-5" data-lenis-prevent tabIndex={0}>
        {captions.length === 0 && <li className="text-muted-foreground">Captions appear when someone speaks.</li>}
        {captions.map(({ streamInfo, participantInfo, text }) => (
          <li key={streamInfo.attributes?.['lk.segment_id'] ?? streamInfo.id}>
            <span className="font-bold">
              {participantInfo.identity === localParticipant.identity ? 'You' : 'Interviewer'}:
            </span>{' '}
            {text}
          </li>
        ))}
        <li ref={end} aria-hidden />
      </ol>
    </section>
  );
}
