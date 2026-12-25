'use client';

import {
  CameraIcon,
  CheckIcon,
  CircleAlertIcon,
  MicIcon,
  PlayIcon,
  Volume2Icon,
  WifiIcon,
  type LucideIcon,
} from 'lucide-react';
import { useEffect, useEffectEvent, useId, useRef, useState } from 'react';

import { Panel } from '@/components/panel';
import { SelectField } from '@/components/selectField';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

import { useInterview } from '../api/hooks/useInterview';
import { MediaHelp } from '../media/mediaHelp';
import { getSoundHelp } from '../media/permissionGuides';
import { getPlatform } from '../media/platform';
import { useDeviceOptions } from '../media/useDeviceOptions';
import { useMedia } from '../media/useMedia';
import { useMicrophoneSilence } from '../media/useMicrophoneSilence';
import { useOutputChange } from '../media/useOutputChange';
import { VoiceBars } from '../media/voiceBars';
import type { MediaDevice, MediaKind, MediaStore } from '../types';
import { TrackVideo } from './trackVideo';

type ComputerStepProps = {
  media: MediaStore;
  needsCamera: boolean;
  /** Nobody goes on before the camera gives a picture. */
  isCameraRequired: boolean;
  /** False when it is only for camera checks. */
  isCameraRecorded: boolean;
  /** They were already in the call, so they may go back without a test. */
  canSkip: boolean;
  onDone: () => void;
};

type CheckResult = { status: 'waiting' | 'running' | 'ok' | 'warning' | 'blocked' | 'problem'; text: string };
type SpeakerState =
  | 'waiting'
  | 'playing'
  /** Only the candidate knows whether they heard it. */
  | 'played'
  | 'heard'
  | 'silent'
  /** The browser did not play it. */
  | 'failed'
  /** Another speaker or headset since the last test. */
  | 'changed';

const WAITING: CheckResult = { status: 'waiting', text: 'Not tested yet' };
const TESTING: CheckResult = { status: 'running', text: 'Testing your connection' };
const SLOW_MS = 1500;

const BADGES = {
  waiting: { variant: 'secondary', label: 'Waiting' },
  running: { variant: 'sun', label: 'Checking' },
  ok: { variant: 'success', label: 'Ready' },
  warning: { variant: 'warning', label: 'Use captions' },
  blocked: { variant: 'destructive', label: 'Blocked' },
  problem: { variant: 'destructive', label: 'Problem' },
} as const;

const SPEAKER_RESULTS: Record<SpeakerState, CheckResult> = {
  waiting: { status: 'waiting', text: 'Press Play a sound' },
  playing: { status: 'running', text: 'Playing three notes' },
  played: { status: 'running', text: 'Did you hear three notes?' },
  heard: { status: 'ok', text: 'You heard the sound' },
  silent: { status: 'warning', text: 'No sound. You can still go on, with captions in the call.' },
  failed: { status: 'problem', text: 'The sound did not play' },
  changed: { status: 'waiting', text: 'Your sound device changed. Test it again' },
};

const SPEAKER_TEXTS: Record<Exclude<SpeakerState, 'silent'>, string> = {
  waiting: 'We play three notes. Listen in your headset, or in your speaker if you have none.',
  playing: 'Listen for three notes.',
  played: 'Did you hear three notes?',
  heard: '',
  failed: 'Your browser did not play the sound. Press Play again.',
  changed: 'You connected or removed a headset or a speaker. Play the sound again to be sure.',
};

/** What happens without a finished speaker test. Nothing while the sound plays. */
const SPEAKER_WARNINGS: Partial<Record<SpeakerState, string>> = {
  waiting: 'You did not test your speaker yet. Captions are available in the call.',
  played: 'Tell us if you heard the sound. If not, captions are available in the call.',
  failed: 'We could not test your speaker. Captions are available in the call.',
  changed: 'Your sound device changed after the test. Captions are available in the call.',
};

const testInternet = async (refetch: ReturnType<typeof useInterview>['refetch']): Promise<CheckResult> => {
  const startedAt = performance.now();
  const { isError } = await refetch();
  const took = Math.round(performance.now() - startedAt);
  if (isError || !navigator.onLine)
    return { status: 'problem', text: 'We could not reach the interview. Check your connection.' };
  if (took > SLOW_MS) return { status: 'ok', text: `Connected, but slow (${took} ms). Move closer to your router.` };
  return { status: 'ok', text: `Connected (${took} ms)` };
};

const getDeviceResult = (device: MediaDevice<unknown>, isProven: boolean, texts: { ok: string; on: string }) => {
  const results: Record<MediaDevice<unknown>['status'], CheckResult> = {
    off: WAITING,
    asking: { status: 'running', text: 'Waiting for your browser' },
    on: isProven ? { status: 'ok', text: texts.ok } : { status: 'running', text: texts.on },
    problem: {
      status: device.issue?.code.startsWith('blocked') ? 'blocked' : 'problem',
      text: device.issue?.title ?? 'It did not start',
    },
  };
  return results[device.status];
};

/** A check only says "Ready" after something was measured, or the candidate confirmed it. */
export function ComputerStep({
  media,
  needsCamera,
  isCameraRequired,
  isCameraRecorded,
  canSkip,
  onDone,
}: ComputerStepProps) {
  const { microphone, camera } = useMedia(media);
  const { refetch } = useInterview();
  // Also true when they come back to this step with everything still on.
  const hasStarted = microphone.status !== 'off';
  const [internet, setInternet] = useState<CheckResult>(hasStarted ? TESTING : WAITING);
  const [speaker, setSpeaker] = useState<SpeakerState>('waiting');
  const [isHeard, setIsHeard] = useState(false);
  const [isSeen, setIsSeen] = useState(false);
  const [notChanged, setNotChanged] = useState<MediaKind | null>(null);
  const resultsRef = useRef<HTMLElement>(null);
  const continueRef = useRef<HTMLButtonElement>(null);
  const playRef = useRef<HTMLButtonElement>(null);
  /** Goes up with each new test, so a sound from before does not answer for it. */
  const soundTest = useRef(0);
  const warningId = useId();

  const devices = needsCamera ? [microphone, camera] : [microphone];
  const getOptions = useDeviceOptions(devices.filter(({ status }) => status === 'on').length);
  const isMicrophoneOn = microphone.status === 'on';
  const isSilent = useMicrophoneSilence(media, isMicrophoneOn && !isHeard);

  // From the first sound on, also while the microphone is gone: removing a headset removes both.
  useOutputChange(speaker !== 'waiting', () => {
    if (speaker === 'played' || speaker === 'heard' || speaker === 'silent') setSpeaker('changed');
  });

  const onReturn = useEffectEvent(() => {
    if (hasStarted) void testInternet(refetch).then(setInternet);
  });
  useEffect(() => {
    onReturn();
    // Loaded before the click. Waiting for it after the click could cost the permission that the click gives.
    void import('livekit-client').catch(() => undefined);
  }, []);

  const openMedia = () => {
    void media.open({ camera: needsCamera });
    // The pressed button goes away, so the focus moves to where the answers appear.
    resultsRef.current?.focus();
  };

  const startTest = () => {
    setIsHeard(false);
    soundTest.current += 1;
    setSpeaker('waiting');
    setInternet(TESTING);
    void testInternet(refetch).then(setInternet);
    openMedia();
  };

  const skip = () => {
    // From this click, so the browser may ask and may play sound.
    void media.open({ camera: needsCamera });
    onDone();
  };

  const play = async () => {
    if (speaker === 'playing') return;
    soundTest.current += 1;
    const test = soundTest.current;
    setSpeaker('playing');
    const result = await media.playTestSound().then(
      () => 'played' as const,
      () => 'failed' as const,
    );
    if (soundTest.current === test) setSpeaker(result);
  };

  const confirmSound = () => {
    setSpeaker('heard');
    continueRef.current?.focus();
  };

  const denySound = () => {
    setSpeaker('silent');
    // The pressed button goes away. This one is what to try next.
    playRef.current?.focus();
  };

  const choose = async (kind: MediaKind, deviceId: string) => {
    setNotChanged(null);
    if (kind === 'microphone') setIsHeard(false);
    await media.choose(kind, deviceId);
    const now = media.getState()[kind];
    if (now.status === 'on' && now.deviceId !== deviceId) setNotChanged(kind);
  };

  const cameraResult = getDeviceResult(camera, isSeen, { ok: 'Your camera works', on: 'Starting' });
  const microphoneResult = getDeviceResult(microphone, isHeard, {
    ok: 'We can hear you',
    on: isSilent ? 'This microphone gives no sound at all' : 'Say “Hello, I am ready”',
  });
  const checks = [
    ...(needsCamera ? [{ label: 'Camera', icon: CameraIcon, result: cameraResult }] : []),
    { label: 'Internet', icon: WifiIcon, result: internet },
    { label: 'Microphone', icon: MicIcon, result: microphoneResult },
    { label: 'Speaker', icon: Volume2Icon, result: hasStarted ? SPEAKER_RESULTS[speaker] : WAITING },
  ];
  const isReady = checks.every(({ result }) => result.status === 'ok' || result.status === 'warning');
  const isCameraMissing = isCameraRequired && cameraResult.status !== 'ok';
  const isAsking = devices.some(({ status }) => status === 'asking');

  const warnings = [
    microphone.status === 'problem' && 'Without a microphone, you answer in the chat.',
    isMicrophoneOn &&
      !isHeard &&
      'We did not hear you yet. If your microphone does not work, you can answer in the chat.',
    isCameraMissing && 'You can only start with your camera on. Turn it on to continue.',
    needsCamera &&
      !isCameraRequired &&
      cameraResult.status !== 'ok' &&
      (isCameraRecorded
        ? 'Without a camera, the recording does not show you.'
        : 'Without a camera, the hiring team sees a note that it was off.'),
    internet.status === 'problem' && 'With a bad connection, the call can stop.',
    SPEAKER_WARNINGS[speaker],
  ].filter((warning) => typeof warning === 'string');

  const cannotHear = microphone.status === 'problem';
  const cannotSee = needsCamera && camera.status === 'problem';
  let title = 'Test your computer';
  let text = needsCamera
    ? 'We check your camera, internet, microphone and speaker, so nothing surprises you later. Your browser asks if we may use your camera and microphone. Press Allow.'
    : 'We check your internet, microphone and speaker, so nothing surprises you later. Your browser asks if we may use your microphone. Press Allow. This interview does not use your camera.';
  if (cannotHear || cannotSee) {
    title = `We cannot ${[cannotSee && 'see', cannotHear && 'hear'].filter(Boolean).join(' or ')} you yet`;
    text = 'The steps on this page help you to fix it.';
  } else if (isReady) {
    title = speaker === 'heard' ? 'Everything works' : 'You can go on';
    text = 'You are ready for the interview.';
  } else if (hasStarted) {
    title = 'Checking your computer';
    text = 'This takes less than a minute.';
  }

  const pickers = [
    ...(needsCamera ? [{ kind: 'camera' as const, label: 'Camera', device: camera }] : []),
    { kind: 'microphone' as const, label: 'Microphone', device: microphone },
  ]
    .map((picker) => ({ ...picker, ...getOptions(picker.kind, picker.device.deviceId) }))
    .filter(({ options }) => options.length > 1);

  const bars = (
    <VoiceBars media={media} isPaused={!isMicrophoneOn || speaker === 'playing'} onVoice={() => setIsHeard(true)} />
  );
  const silentHelp = isSilent && !isHeard && (
    <>
      <p>We get no sound at all. Check the mute button of your microphone or headset, or choose another microphone.</p>
      <Button type="button" variant="outline" onClick={() => void media.retry('microphone')}>
        Turn it on again
      </Button>
    </>
  );

  return (
    <div className="flex flex-col gap-8">
      <div className="max-w-3xl space-y-2">
        <h1>{title}</h1>
        <p className="text-lg">{text}</p>
      </div>

      <div className="grid items-start gap-6 panel:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)] panel:gap-8">
        <div className="flex min-w-0 flex-col gap-4">
          {needsCamera ? (
            <CameraPicture
              camera={camera}
              isSeen={isSeen}
              onSeen={() => setIsSeen(true)}
              onTurnOn={hasStarted ? openMedia : startTest}
            />
          ) : (
            <div className="flex min-h-56 flex-col items-center justify-center gap-3 rounded-xl bg-secondary p-5 text-center panel:aspect-16/10">
              {bars}
              <h2>{getMicrophoneTitle(microphone, isHeard)}</h2>
              {isMicrophoneOn && !silentHelp && (
                <p>{isHeard ? 'The bars move when you speak.' : 'Use your normal voice.'}</p>
              )}
              {silentHelp}
            </div>
          )}
          {pickers.length > 0 && (
            <div className="grid gap-4 sm:grid-cols-2">
              {pickers.map(({ kind, label, device, options, value }) => (
                <SelectField
                  key={kind}
                  label={label}
                  options={options}
                  value={value}
                  disabled={device.status === 'asking'}
                  error={
                    notChanged === kind
                      ? { message: `That ${kind} did not start, so we use the one from before.` }
                      : undefined
                  }
                  onValueChange={(deviceId) => {
                    if (deviceId && deviceId !== value) void choose(kind, deviceId);
                  }}
                />
              ))}
            </div>
          )}
        </div>

        <div className="flex min-w-0 flex-col gap-4">
          <section ref={resultsRef} tabIndex={-1} aria-label="Results" className="outline-none">
            <ul className="flex flex-col gap-4">
              {checks.map((check, index) => (
                <CheckRow key={check.label} {...check} index={index} />
              ))}
            </ul>
          </section>

          {microphone.issue && <MediaHelp issue={microphone.issue} takesFocus onCheck={openMedia} />}
          {needsCamera && camera.issue && (
            <MediaHelp issue={camera.issue} takesFocus={!microphone.issue} onCheck={openMedia} />
          )}

          {needsCamera && isMicrophoneOn && !isHeard && (
            <Panel
              tone="mint"
              className="items-center text-center duration-300 zoom-in-95 slide-in-from-bottom-2 motion-safe:animate-in"
            >
              {bars}
              <h2>Say “Hello, I am ready”</h2>
              {silentHelp || <p>Use your normal voice.</p>}
            </Panel>
          )}

          {hasStarted && !isAsking && speaker !== 'heard' && (
            <Panel tone="mint" className="duration-300 zoom-in-95 slide-in-from-bottom-2 motion-safe:animate-in">
              <h2>Check your speaker</h2>
              <p role="status">
                {speaker === 'silent'
                  ? `${getSoundHelp(getPlatform())} Then play it again. You can also go on: captions are available in the call.`
                  : SPEAKER_TEXTS[speaker]}
              </p>
              <div className="flex flex-wrap gap-3">
                {/* Stays focusable while it plays, so the keyboard does not lose its place. */}
                <Button
                  ref={playRef}
                  type="button"
                  variant="outline"
                  disabled={speaker === 'playing'}
                  focusableWhenDisabled
                  onClick={() => void play()}
                >
                  <PlayIcon aria-hidden />
                  {speaker === 'waiting' ? 'Play a sound' : speaker === 'playing' ? 'Playing' : 'Play again'}
                </Button>
                {speaker === 'played' && (
                  <>
                    <Button type="button" onClick={confirmSound}>
                      Yes, I heard it
                    </Button>
                    <Button type="button" variant="ghost" onClick={denySound}>
                      No sound
                    </Button>
                  </>
                )}
              </div>
            </Panel>
          )}
        </div>
      </div>

      <div className="flex flex-col gap-4">
        {hasStarted && !isAsking && !isReady && (
          <div id={warningId} className="max-w-3xl space-y-1 text-muted-foreground">
            {warnings.map((warning) => (
              <p key={warning}>{warning}</p>
            ))}
          </div>
        )}
        <div className="flex flex-wrap gap-3">
          {!hasStarted && (
            <Button type="button" size="lg" onClick={startTest}>
              Start the test
            </Button>
          )}
          {hasStarted && !isAsking && (
            <>
              <Button
                ref={continueRef}
                type="button"
                size="lg"
                variant={isReady ? 'default' : 'outline'}
                aria-describedby={isReady ? undefined : warningId}
                focusableWhenDisabled
                disabled={isCameraMissing}
                onClick={() => {
                  if (!isCameraMissing) onDone();
                }}
              >
                {isReady || isCameraMissing ? 'Continue' : 'Continue anyway'}
              </Button>
              <Button type="button" size="lg" variant={isReady ? 'outline' : 'ghost'} onClick={startTest}>
                Test again
              </Button>
            </>
          )}
          {canSkip && !isCameraRequired && (!hasStarted || isAsking) && (
            <Button type="button" size="lg" variant="outline" onClick={skip}>
              Skip and go back in
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}

const getMicrophoneTitle = ({ status, issue }: MediaDevice<unknown>, isHeard: boolean) => {
  if (status === 'off') return 'Your voice shows here';
  if (status === 'asking') return 'Turning on your microphone';
  if (status === 'problem') return issue?.title ?? 'Your microphone did not start';
  return isHeard ? 'We can hear you' : 'Say “Hello, I am ready”';
};

const getCameraTitle = ({ status, issue }: MediaDevice<unknown>) => {
  if (status === 'off') return 'Your camera picture shows here';
  if (status === 'problem') return issue?.title ?? 'Your camera did not start';
  return 'Turning on your camera';
};

type CameraPictureProps = {
  camera: ReturnType<MediaStore['getState']>['camera'];
  isSeen: boolean;
  onSeen: () => void;
  onTurnOn: () => void;
};

function CameraPicture({ camera, isSeen, onSeen, onTurnOn }: CameraPictureProps) {
  // Stays on screen while another camera starts.
  const track = camera.status === 'on' || camera.status === 'asking' ? camera.track : null;
  return (
    <div className="relative aspect-16/10 overflow-hidden rounded-xl bg-secondary">
      {track ? (
        <>
          <TrackVideo
            track={track}
            onLoadedData={onSeen}
            aria-label="Your camera"
            className="absolute inset-0 size-full -scale-x-100 object-cover"
          />
          {isSeen && camera.status === 'on' && (
            <span className="absolute bottom-4 left-4 flex min-h-9 items-center gap-2 rounded-full bg-secondary px-3.5 font-bold duration-300 zoom-in-90 motion-safe:animate-in">
              <CheckIcon aria-hidden className="size-4.5" />
              Your camera works
            </span>
          )}
        </>
      ) : (
        <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 p-5 text-center">
          <span className="grid size-18 place-items-center rounded-full bg-background">
            <CameraIcon aria-hidden className="size-8" />
          </span>
          <p className="font-bold">{getCameraTitle(camera)}</p>
          {(camera.status === 'off' || camera.status === 'problem') && (
            <Button type="button" onClick={onTurnOn}>
              Turn on the camera
            </Button>
          )}
        </div>
      )}
    </div>
  );
}

type CheckRowProps = { label: string; icon: LucideIcon; result: CheckResult; index: number };

function CheckRow({ label, icon: Icon, result, index }: CheckRowProps) {
  const badge = BADGES[result.status];
  const isBad = result.status === 'problem' || result.status === 'blocked';
  return (
    <li
      className="flex items-center gap-3 duration-300 fill-mode-backwards fade-in slide-in-from-bottom-2 motion-safe:animate-in"
      style={{ animationDelay: `${index * 80}ms` }}
    >
      <span
        className={cn(
          'grid size-11 shrink-0 place-items-center rounded-full',
          isBad ? 'bg-danger text-danger-foreground' : 'bg-secondary text-primary',
        )}
      >
        <Icon aria-hidden className="size-5.5" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block font-bold">{label}</span>
        <span role="status" className="block text-muted-foreground">
          {result.text}
        </span>
      </span>
      <Badge variant={badge.variant}>
        {result.status === 'ok' && <CheckIcon aria-hidden className="duration-300 zoom-in-0 motion-safe:animate-in" />}
        {isBad && <CircleAlertIcon aria-hidden />}
        {badge.label}
      </Badge>
    </li>
  );
}
