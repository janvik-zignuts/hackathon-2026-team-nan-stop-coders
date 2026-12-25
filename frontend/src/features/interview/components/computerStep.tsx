'use client';

import { useMediaDeviceSelect, usePreviewTracks, useTrackVolume } from '@livekit/components-react';
import { Track, type LocalAudioTrack, type LocalTrack, type LocalVideoTrack } from 'livekit-client';
import { CameraIcon, CheckIcon, CircleAlertIcon, MicIcon, Volume2Icon, WifiIcon, type LucideIcon } from 'lucide-react';
import { useCallback, useEffect, useEffectEvent, useState, type ReactNode } from 'react';

import { Panel } from '@/components/panel';
import { SelectField } from '@/components/selectField';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';

import { useInterview } from '../api/hooks/useInterview';
import { playTestSound } from '../playTestSound';
import type { Devices } from '../types';
import { TrackVideo } from './trackVideo';

type ComputerStepProps = {
  needsCamera: boolean;
  /** They were already in the call, so they may go back without a test. */
  canSkip: boolean;
  onDone: (devices: Devices) => void;
};

type CheckResult = { status: 'waiting' | 'running' | 'ok' | 'problem'; text: string };
const WAITING: CheckResult = { status: 'waiting', text: 'Not tested yet' };

const SLOW_MS = 1500;
/** Sound below -60 dB does not count, so a quiet room stays at zero. */
const METER_OPTIONS = { fftSize: 32, smoothingTimeConstant: 0, minDecibels: -60, maxDecibels: -10 };
const VOICE_LEVEL = 0.15;

const PROBLEM_TEXTS: Record<string, string> = {
  NotAllowedError: 'Your browser blocks it.',
  NotFoundError: 'Not found. Plug one in and test again.',
  OverconstrainedError: 'This one is not connected any more. Choose another.',
  NotReadableError: 'Another app uses it. Close that app and test again.',
};

const toOptions = (devices: MediaDeviceInfo[]) =>
  devices
    .filter(({ deviceId }) => deviceId)
    .map(({ deviceId, label }, index) => ({ value: deviceId, label: label || `Device ${index + 1}` }));

const BADGES = {
  waiting: { variant: 'secondary', label: 'Waiting' },
  running: { variant: 'secondary', label: 'Testing' },
  ok: { variant: 'success', label: 'Works' },
  problem: { variant: 'destructive', label: 'Problem' },
} as const;

export function ComputerStep({ needsCamera, canSkip, onDone }: ComputerStepProps) {
  // Each test starts from nothing, also after a permission changed.
  const [attempt, setAttempt] = useState(0);
  const [devices, setDevices] = useState<Devices>({});
  const actions = canSkip && (
    <Button type="button" size="lg" variant="outline" onClick={() => onDone(devices)}>
      Skip and go back in
    </Button>
  );
  return (
    <div className="flex max-w-3xl flex-col gap-6">
      <div className="space-y-2">
        <h1>Test your computer</h1>
        <p className="text-muted-foreground">
          {needsCamera
            ? 'Your browser asks for your camera and microphone. The interviewers need to hear you, and the camera is part of the recording.'
            : 'Your browser asks for your microphone. This interview does not use your camera.'}
        </p>
      </div>
      {attempt === 0 ? (
        <div className="flex flex-wrap gap-3">
          <Button type="button" size="lg" onClick={() => setAttempt(1)}>
            Start the test
          </Button>
          {actions}
        </div>
      ) : (
        <DeviceTest
          key={attempt}
          needsCamera={needsCamera}
          devices={devices}
          onDevices={setDevices}
          onRetry={() => setAttempt(attempt + 1)}
          onDone={() => onDone(devices)}
          actions={actions}
        />
      )}
    </div>
  );
}

type DeviceTestProps = {
  needsCamera: boolean;
  devices: Devices;
  onDevices: (devices: Devices) => void;
  onRetry: () => void;
  onDone: () => void;
  actions: ReactNode;
};

/** A check only says "Works" after something was measured, or the candidate confirmed it. */
function DeviceTest({ needsCamera, devices, onDevices, onRetry, onDone, actions }: DeviceTestProps) {
  const { refetch } = useInterview();
  const [errorName, setErrorName] = useState<string | null>(null);
  const [heardTrack, setHeardTrack] = useState<LocalTrack | null>(null);
  const [seenTrack, setSeenTrack] = useState<LocalTrack | null>(null);
  const [internet, setInternet] = useState<CheckResult>({ status: 'running', text: 'Testing…' });
  const [speaker, setSpeaker] = useState<CheckResult>(WAITING);
  const [isPlaying, setIsPlaying] = useState(false);

  const onError = useCallback((error: Error) => setErrorName(error.name), []);
  const tracks = usePreviewTracks(
    {
      audio: devices.microphoneId ? { deviceId: { exact: devices.microphoneId } } : true,
      video: needsCamera && (devices.cameraId ? { deviceId: { exact: devices.cameraId } } : true),
    },
    onError,
  );
  const audio = tracks?.find((track): track is LocalAudioTrack => track.kind === Track.Kind.Audio);
  const video = tracks?.find((track): track is LocalVideoTrack => track.kind === Track.Kind.Video);
  // Device names are only known after the permission.
  const requestPermissions = tracks !== undefined;
  const microphones = useMediaDeviceSelect({ kind: 'audioinput', requestPermissions }).devices;
  const cameras = useMediaDeviceSelect({ kind: 'videoinput', requestPermissions: requestPermissions && needsCamera });

  useEffect(() => {
    const startedAt = performance.now();
    void refetch().then(({ isError }) => {
      const took = Math.round(performance.now() - startedAt);
      if (isError || !navigator.onLine)
        setInternet({ status: 'problem', text: 'We could not reach the interview. Check your connection.' });
      else if (took > SLOW_MS)
        setInternet({ status: 'ok', text: `Connected, but slow (${took} ms). Move closer to your router.` });
      else setInternet({ status: 'ok', text: `Connected (${took} ms)` });
    });
  }, [refetch]);

  const isBlocked = errorName === 'NotAllowedError';
  const problem: CheckResult | null = errorName
    ? {
        status: 'problem',
        text: PROBLEM_TEXTS[errorName] ?? 'It could not be turned on. Test again.',
      }
    : null;
  const microphone: CheckResult =
    problem ??
    (audio && heardTrack === audio
      ? { status: 'ok', text: 'We can hear you' }
      : { status: 'running', text: audio ? 'Say “Hello, I am ready”' : 'Waiting for your browser…' });
  const camera: CheckResult =
    problem ??
    (video && seenTrack === video
      ? { status: 'ok', text: 'Your camera works' }
      : { status: 'running', text: 'Starting…' });
  const checks = [
    ...(needsCamera ? [{ label: 'Camera', icon: CameraIcon, result: camera }] : []),
    { label: 'Internet', icon: WifiIcon, result: internet },
    { label: 'Microphone', icon: MicIcon, result: microphone },
    { label: 'Speaker', icon: Volume2Icon, result: speaker },
  ];
  const isReady = checks.every(({ result }) => result.status === 'ok');

  const play = async () => {
    setIsPlaying(true);
    await playTestSound().catch(() => undefined);
    setIsPlaying(false);
    setSpeaker({ status: 'running', text: 'Did you hear three notes?' });
  };

  return (
    <>
      {isBlocked && (
        <Panel tone="coral" role="alert">
          <h2>Turn your {needsCamera ? 'camera and microphone' : 'microphone'} back on</h2>
          <ol className="list-decimal space-y-1 pl-5">
            <li>Press the camera or lock icon beside the web address.</li>
            <li>Set {needsCamera ? 'Camera and Microphone' : 'Microphone'} to Allow.</li>
            <li>Come back here and test again.</li>
          </ol>
        </Panel>
      )}
      {video && (
        <TrackVideo
          track={video}
          onLoadedData={() => setSeenTrack(video)}
          aria-label="Your camera"
          className="aspect-video w-full -scale-x-100 rounded-xl bg-foreground object-cover"
        />
      )}
      {!isBlocked && (
        <>
          <div className="grid gap-4 empty:hidden sm:grid-cols-2">
            {needsCamera && cameras.devices.length > 0 && (
              <SelectField
                label="Camera"
                options={toOptions(cameras.devices)}
                value={devices.cameraId ?? video?.mediaStreamTrack.getSettings().deviceId ?? null}
                onValueChange={(cameraId) => cameraId && onDevices({ ...devices, cameraId })}
              />
            )}
            {microphones.length > 0 && (
              <SelectField
                label="Microphone"
                options={toOptions(microphones)}
                value={devices.microphoneId ?? audio?.mediaStreamTrack.getSettings().deviceId ?? null}
                onValueChange={(microphoneId) => microphoneId && onDevices({ ...devices, microphoneId })}
              />
            )}
          </div>
          {audio && <VoiceMeter track={audio} onHeard={() => setHeardTrack(audio)} />}
          <Panel>
            <h2>Can you hear a sound?</h2>
            <p>We play three short notes. Turn your volume up first.</p>
            <div className="flex flex-wrap gap-3">
              <Button type="button" variant="secondary" disabled={isPlaying} onClick={() => void play()}>
                <Volume2Icon aria-hidden />
                {isPlaying ? 'Playing…' : 'Play the sound'}
              </Button>
              {speaker.status === 'running' && (
                <>
                  <Button type="button" onClick={() => setSpeaker({ status: 'ok', text: 'You heard the sound' })}>
                    Yes, I heard it
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() =>
                      setSpeaker({
                        status: 'problem',
                        text: 'Turn the volume up, or choose another speaker on your computer.',
                      })
                    }
                  >
                    No sound
                  </Button>
                </>
              )}
            </div>
          </Panel>
        </>
      )}
      <Panel>
        <h2>Results</h2>
        <ul className="flex flex-col gap-4">
          {checks.map((check) => (
            <CheckRow key={check.label} {...check} />
          ))}
        </ul>
      </Panel>
      <div className="flex flex-wrap gap-3">
        {isReady && (
          <Button type="button" size="lg" onClick={onDone}>
            Continue
          </Button>
        )}
        <Button type="button" size="lg" variant={isReady ? 'outline' : 'default'} onClick={onRetry}>
          Test again
        </Button>
        {!isReady && actions}
      </div>
    </>
  );
}

/** Apart from the rest, because the volume changes 30 times a second. */
function VoiceMeter({ track, onHeard }: { track: LocalAudioTrack; onHeard: () => void }) {
  const volume = useTrackVolume(track, METER_OPTIONS);
  const heard = useEffectEvent(onHeard);
  const isVoice = volume > VOICE_LEVEL;
  useEffect(() => {
    if (isVoice) heard();
  }, [isVoice]);
  return (
    <Panel tone="mint">
      <h2>Say “Hello, I am ready”</h2>
      <p>Use your normal voice. The bar moves when we hear you.</p>
      <div aria-hidden className="h-3 overflow-hidden rounded-full bg-background">
        <div className="h-full origin-left bg-primary" style={{ transform: `scaleX(${Math.min(1, volume * 1.5)})` }} />
      </div>
    </Panel>
  );
}

function CheckRow({ label, icon: Icon, result }: { label: string; icon: LucideIcon; result: CheckResult }) {
  const badge = BADGES[result.status];
  return (
    <li className="flex items-start gap-3">
      <Icon aria-hidden className="mt-0.5 size-5 shrink-0 text-primary" />
      <span className="min-w-0 flex-1">
        <span className="block font-bold">{label}</span>
        <span role="status" className="text-muted-foreground">
          {result.text}
        </span>
      </span>
      <Badge variant={badge.variant}>
        {result.status === 'ok' && <CheckIcon aria-hidden />}
        {result.status === 'problem' && <CircleAlertIcon aria-hidden />}
        {badge.label}
      </Badge>
    </li>
  );
}
