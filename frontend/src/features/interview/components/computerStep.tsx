'use client';

import {
  ArrowRightIcon,
  CameraIcon,
  CheckIcon,
  CircleAlertIcon,
  InfoIcon,
  MicIcon,
  WifiIcon,
  type LucideIcon,
} from 'lucide-react';
import { useEffect, useEffectEvent, useId, useRef, useState, type ReactNode } from 'react';

import { Panel } from '@/components/panel';
import { SelectField } from '@/components/selectField';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

import { useInterview } from '../api/hooks/useInterview';
import { MediaHelp } from '../media/mediaHelp';
import { useDeviceOptions } from '../media/useDeviceOptions';
import { useMedia } from '../media/useMedia';
import { useMicrophoneSilence } from '../media/useMicrophoneSilence';
import { VoiceBars } from '../media/voiceBars';
import type { MediaDevice, MediaKind, MediaStore, StepPosition } from '../types';
import { CameraPicture } from './cameraPicture';
import { StepFooter } from './stepFooter';
import { StepHero } from './stepHero';

type ComputerStepProps = {
  media: MediaStore;
  position: StepPosition;
  needsCamera: boolean;
  /** Nobody goes on before the camera gives a picture. */
  isCameraRequired: boolean;
  /** False when it is only for camera checks. */
  isCameraRecorded: boolean;
  /** They were already in the call, so they may go back without a test. */
  canSkip: boolean;
  /** Left out when there is no step before this one to go back to. */
  onBack?: () => void;
  onDone: () => void;
};

type CheckResult = { status: 'waiting' | 'running' | 'ok' | 'blocked' | 'problem'; text: string };
const WAITING: CheckResult = { status: 'waiting', text: 'Not tested yet' };
const TESTING: CheckResult = { status: 'running', text: 'Testing your connection' };
const SLOW_MS = 1500;

const BADGES = {
  waiting: { variant: 'secondary', label: 'Waiting' },
  running: { variant: 'sun', label: 'Checking' },
  ok: { variant: 'success', label: 'Ready' },
  blocked: { variant: 'destructive', label: 'Blocked' },
  problem: { variant: 'destructive', label: 'Problem' },
} as const;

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

/** A check only says "Ready" after something was measured. */
export function ComputerStep({
  media,
  position,
  needsCamera,
  isCameraRequired,
  isCameraRecorded,
  canSkip,
  onBack,
  onDone,
}: ComputerStepProps) {
  const { microphone, camera } = useMedia(media);
  const { refetch } = useInterview();
  // Also true when they come back to this step with everything still on.
  const hasStarted = microphone.status !== 'off';
  const [internet, setInternet] = useState<CheckResult>(hasStarted ? TESTING : WAITING);
  const [isHeard, setIsHeard] = useState(false);
  const [isSeen, setIsSeen] = useState(false);
  const [notChanged, setNotChanged] = useState<MediaKind | null>(null);
  const resultsRef = useRef<HTMLElement>(null);
  const warningId = useId();

  const devices = needsCamera ? [microphone, camera] : [microphone];
  const getOptions = useDeviceOptions(devices.filter(({ status }) => status === 'on').length);
  const isMicrophoneOn = microphone.status === 'on';
  const isSilent = useMicrophoneSilence(media, isMicrophoneOn && !isHeard);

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

  const checkInternet = () => {
    setInternet(TESTING);
    void testInternet(refetch).then(setInternet);
  };

  const startTest = () => {
    setIsHeard(false);
    checkInternet();
    openMedia();
  };

  const skip = () => {
    // From this click, so the browser may ask and may play sound.
    void media.open({ camera: needsCamera });
    onDone();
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
    ...(needsCamera
      ? [
          {
            label: 'Camera',
            icon: CameraIcon,
            purpose: isCameraRecorded ? 'For the recording' : 'For the camera checks',
            result: cameraResult,
          },
        ]
      : []),
    { label: 'Internet', icon: WifiIcon, purpose: 'For the call', result: internet },
    { label: 'Microphone', icon: MicIcon, purpose: 'For your answers', result: microphoneResult },
  ];
  const isReady = checks.every(({ result }) => result.status === 'ok');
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
  ].filter((warning) => typeof warning === 'string');

  const cannotHear = microphone.status === 'problem';
  const cannotSee = needsCamera && camera.status === 'problem';
  let title = 'Test your computer';
  let text = needsCamera
    ? 'We check your camera, internet and microphone, so nothing surprises you later. Your browser asks if we may use your camera and microphone. Press Allow.'
    : 'We check your internet and microphone, so nothing surprises you later. Your browser asks if we may use your microphone. Press Allow. This interview does not use your camera.';
  if (cannotHear || cannotSee) {
    title = `We cannot ${[cannotSee && 'see', cannotHear && 'hear'].filter(Boolean).join(' or ')} you yet`;
    text = 'The steps on this page help you to fix it.';
  } else if (isReady) {
    title = 'Everything works';
    text = 'You are ready for the interview.';
  } else if (hasStarted) {
    title = 'Checking your computer';
    text = 'This takes less than a minute.';
  }

  const getPicker = (kind: MediaKind, label: string, device: MediaDevice<unknown>) => {
    const { options, value } = getOptions(kind, device.deviceId);
    if (options.length < 2) return null;
    return (
      <SelectField
        label={`Choose a ${label}`}
        hideLabel
        options={options}
        value={value}
        disabled={device.status === 'asking'}
        error={
          notChanged === kind ? { message: `That ${label} did not start, so we use the one from before.` } : undefined
        }
        onValueChange={(deviceId) => {
          if (deviceId && deviceId !== value) void choose(kind, deviceId);
        }}
      />
    );
  };

  const bars = <VoiceBars media={media} isPaused={!isMicrophoneOn} onVoice={() => setIsHeard(true)} />;
  const silentHelp = isSilent && !isHeard && (
    <>
      <p>We get no sound at all. Check the mute button of your microphone or headset, or choose another microphone.</p>
      <Button type="button" variant="outline" onClick={() => void media.retry('microphone')}>
        Turn it on again
      </Button>
    </>
  );

  const readyCount = checks.filter(({ result }) => result.status === 'ok').length;
  const details: Partial<Record<string, ReactNode>> = {
    Camera: getPicker('camera', 'camera', camera),
    Internet: internet.status === 'problem' && (
      <Button type="button" variant="outline" className="self-start" onClick={checkInternet}>
        Check again
      </Button>
    ),
    Microphone: (
      <>
        {getPicker('microphone', 'microphone', microphone)}
        {/* Without a camera, the bars take the place of its picture. */}
        {needsCamera && isMicrophoneOn && (
          <div className="flex flex-col items-center gap-2 rounded-lg bg-secondary px-4 py-3 text-center">
            {bars}
            {silentHelp || (
              <p className="font-bold">
                {isHeard ? 'Speak, and the wave follows your voice.' : 'Say “Hello, I am ready”'}
              </p>
            )}
          </div>
        )}
      </>
    ),
  };

  return (
    <div className="flex flex-1 flex-col gap-8">
      <StepHero position={position} title={title} text={text} />

      <div className="grid items-start gap-6 panel:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)] panel:gap-8">
        <div className="flex min-w-0 flex-col gap-4">
          {needsCamera ? (
            <CameraPicture camera={camera} onSeen={() => setIsSeen(true)} onTurnOn={hasStarted ? openMedia : startTest}>
              {isSeen && camera.status === 'on' && (
                <span className="absolute top-4 left-4 flex min-h-9 items-center gap-2 rounded-full bg-secondary px-3.5 font-bold duration-300 zoom-in-90 motion-safe:animate-in">
                  <span aria-hidden className="size-2.5 rounded-full bg-primary" />
                  Your camera works
                </span>
              )}
            </CameraPicture>
          ) : (
            <div className="flex min-h-56 flex-col items-center justify-center gap-3 rounded-xl bg-secondary p-5 text-center panel:aspect-16/10">
              {bars}
              <h2>{getMicrophoneTitle(microphone, isHeard)}</h2>
              {isMicrophoneOn && !silentHelp && (
                <p>{isHeard ? 'Speak, and the wave follows your voice.' : 'Use your normal voice.'}</p>
              )}
              {silentHelp}
            </div>
          )}
          <p className="flex items-start gap-3 rounded-lg bg-muted px-4 py-3">
            <InfoIcon aria-hidden className="mt-0.5 size-5 shrink-0 text-primary" />
            <span className="min-w-0">
              Use an up-to-date browser and a stable connection. Close other tabs and apps, and turn off your VPN.
            </span>
          </p>
        </div>

        <div className="flex min-w-0 flex-col gap-4">
          <Panel ref={resultsRef} tabIndex={-1} aria-labelledby={`${warningId}-devices`} className="outline-none">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 id={`${warningId}-devices`}>Your devices</h2>
              <Badge variant={isReady ? 'success' : 'secondary'}>
                {readyCount} of {checks.length} ready
              </Badge>
            </div>
            <ul className="flex flex-col divide-y">
              {checks.map((check, index) => (
                <CheckRow key={check.label} {...check} index={index}>
                  {details[check.label]}
                </CheckRow>
              ))}
            </ul>
          </Panel>

          {microphone.issue && <MediaHelp issue={microphone.issue} takesFocus onCheck={openMedia} />}
          {needsCamera && camera.issue && (
            <MediaHelp issue={camera.issue} takesFocus={!microphone.issue} onCheck={openMedia} />
          )}
        </div>
      </div>

      <StepFooter
        title="Start"
        text="One last look at the rules, then you go in."
        onBack={onBack}
        notice={
          hasStarted &&
          !isAsking &&
          !isReady && (
            <div id={warningId} className="max-w-3xl space-y-1 text-muted-foreground">
              {warnings.map((warning) => (
                <p key={warning}>{warning}</p>
              ))}
            </div>
          )
        }
      >
        {!hasStarted && (
          <Button type="button" size="lg" onClick={startTest}>
            Start the test
          </Button>
        )}
        {hasStarted && !isAsking && (
          <Button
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
            <ArrowRightIcon aria-hidden />
          </Button>
        )}
        {canSkip && !isCameraRequired && (!hasStarted || isAsking) && (
          <Button type="button" size="lg" variant="outline" onClick={skip}>
            Skip and go back in
          </Button>
        )}
      </StepFooter>
    </div>
  );
}

const getMicrophoneTitle = ({ status, issue }: MediaDevice<unknown>, isHeard: boolean) => {
  if (status === 'off') return 'Your voice shows here';
  if (status === 'asking') return 'Turning on your microphone';
  if (status === 'problem') return issue?.title ?? 'Your microphone did not start';
  return isHeard ? 'We can hear you' : 'Say “Hello, I am ready”';
};

type CheckRowProps = {
  label: string;
  icon: LucideIcon;
  /** What the interview needs it for. */
  purpose: string;
  result: CheckResult;
  index: number;
  children?: ReactNode;
};

function CheckRow({ label, icon: Icon, purpose, result, index, children }: CheckRowProps) {
  const badge = BADGES[result.status];
  const isBad = result.status === 'problem' || result.status === 'blocked';
  return (
    <li
      className="flex flex-col gap-3 py-4 duration-300 fill-mode-backwards fade-in slide-in-from-bottom-2 first:pt-0 last:pb-0 motion-safe:animate-in"
      style={{ animationDelay: `${index * 80}ms` }}
    >
      <div className="flex items-center gap-3">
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
          <span className="block text-sm text-muted-foreground">{purpose}</span>
        </span>
        <Badge variant={badge.variant}>
          {result.status === 'ok' && (
            <CheckIcon aria-hidden className="duration-300 zoom-in-0 motion-safe:animate-in" />
          )}
          {isBad && <CircleAlertIcon aria-hidden />}
          {badge.label}
        </Badge>
      </div>
      <p role="status">{result.text}</p>
      {children}
    </li>
  );
}
