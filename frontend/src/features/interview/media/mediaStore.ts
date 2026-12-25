import type { LocalAudioTrack, LocalVideoTrack } from 'livekit-client';

import type { MediaDevice, MediaKind, MediaState, MediaStore } from '../types';
import { hasDevice, notAnswered, notFound, stoppedWorking, toMediaIssue } from './mediaErrors';
import { getPlatform } from './platform';

type OwnTrack = LocalAudioTrack | LocalVideoTrack;

const OFF = { status: 'off', track: null, issue: null, deviceId: null } as const;
export const INITIAL_MEDIA_STATE: MediaState = { microphone: OFF, camera: OFF };

const AUDIO = { echoCancellation: true, noiseSuppression: true, autoGainControl: true };
const VIDEO = { resolution: { width: 640, height: 360, frameRate: 24 }, facingMode: 'user' } as const;

const ANSWER_MS = 30_000;
const TONES = [523, 659, 784];
/** In seconds. Long enough to notice, and each note starts while the one before it fades. */
const TONE = { every: 0.45, length: 0.6, rise: 0.02, hold: 0.25 };
/** A wireless headset needs a moment to wake up, and would swallow the start. */
const TONE_DELAY = 0.15;
/** Of the full volume. Clear at a normal setting, and safe in a headset. */
const TONE_VOLUME = 0.35;
const TONES_LENGTH = TONE_DELAY + TONE.every * (TONES.length - 1) + TONE.length;
/** Louder than this fills the meter, quieter than the other end leaves it empty. */
const LOUD_DB = -10;
const QUIET_DB = -60;
/** Below what anybody sees, but not 0: a microphone that delivers nothing at all reads exactly 0. */
const ALMOST_ZERO = 0.0001;

const wait = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

const listDevices = async () => {
  try {
    return await navigator.mediaDevices.enumerateDevices();
  } catch {
    return [];
  }
};

/** Owns the candidate's microphone and camera from the test until the end of the interview. */
export function createMediaStore(): MediaStore {
  let state = INITIAL_MEDIA_STATE;
  const listeners = new Set<() => void>();
  /** Goes up with each `close`, so a device that starts later is stopped at once. */
  let session = 0;
  const pending = new Map<MediaKind, Promise<void>>();
  const timers = new Map<MediaKind, ReturnType<typeof setTimeout>>();
  const chosen: Partial<Record<MediaKind, string>> = {};

  let context: AudioContext | null = null;
  let analyser: AnalyserNode | null = null;
  let source: MediaStreamAudioSourceNode | null = null;
  const samples = new Float32Array(1024);

  const set = (kind: MediaKind, change: Partial<MediaDevice<OwnTrack>>) => {
    state = { ...state, [kind]: { ...state[kind], ...change } };
    listeners.forEach((onChange) => onChange());
  };

  // Audio context

  const resumeAudio = () => {
    if (!context || context.state === 'running' || context.state === 'closed') return;
    if (document.visibilityState === 'visible') context.resume().catch(() => undefined);
  };

  /** Call it inside the click, before any `await`: Safari only starts sound from a click. */
  const startAudio = () => {
    if (!context) {
      try {
        context = new AudioContext();
        analyser = context.createAnalyser();
        analyser.fftSize = samples.length;
      } catch {
        context = null;
        return;
      }
      context.addEventListener('statechange', resumeAudio);
      document.addEventListener('visibilitychange', resumeAudio);
      if (state.microphone.track) listenTo(state.microphone.track);
    }
    resumeAudio();
  };

  /**
   * Stays connected for the whole interview: on iOS 27 the microphone goes silent when the camera preview
   * unmounts, unless a running audio context holds it (WebKit bug 325272). Never goes to the speakers.
   */
  const listenTo = (track: LocalAudioTrack) => {
    source?.disconnect();
    source = null;
    if (!context || !analyser) return;
    try {
      source = context.createMediaStreamSource(new MediaStream([track.mediaStreamTrack]));
      source.connect(analyser);
    } catch {
      // Without a meter the microphone still works.
    }
    resumeAudio();
  };

  const stopAudio = () => {
    source?.disconnect();
    document.removeEventListener('visibilitychange', resumeAudio);
    context?.removeEventListener('statechange', resumeAudio);
    context?.close().catch(() => undefined);
    context = analyser = source = null;
  };

  // Devices

  const stopTimer = (kind: MediaKind) => {
    clearTimeout(timers.get(kind));
    timers.delete(kind);
  };

  /** The browser's question can stay open for ever. The answer still counts after the help is shown. */
  const showAsking = (kind: MediaKind) => {
    stopTimer(kind);
    set(kind, { status: 'asking', issue: null });
    timers.set(
      kind,
      setTimeout(() => set(kind, { status: 'problem', issue: notAnswered(kind) }), ANSWER_MS),
    );
  };

  const showOn = (kind: MediaKind, track: OwnTrack) => {
    stopTimer(kind);
    if (kind === 'microphone') listenTo(track as LocalAudioTrack);
    const deviceId = track.mediaStreamTrack.getSettings().deviceId || null;
    set(kind, { status: 'on', track, issue: null, deviceId });
  };

  const showFailure = async (kind: MediaKind, error: unknown, opened: number) => {
    const devices = await listDevices();
    if (opened !== session) return;
    stopTimer(kind);
    set(kind, { status: 'problem', issue: toMediaIssue({ error, kind, devices, platform: getPlatform() }) });
  };

  /** LiveKit may start the track again by itself. Then `Restarted` puts it back to "on". */
  const showLost = async (kind: MediaKind, track: OwnTrack) => {
    const devices = await listDevices();
    const isBack = track.mediaStreamTrack.readyState === 'live';
    if (state[kind].track !== track || isBack || pending.has(kind)) return;
    set(kind, { status: 'problem', issue: hasDevice(devices, kind) ? stoppedWorking(kind) : notFound(kind) });
  };

  const create = async (kinds: MediaKind[], opened: number) => {
    const { createLocalTracks, Track, TrackEvent } = await import('livekit-client');
    if (opened !== session) return;
    const request = (useChosen: boolean) => {
      const device = (kind: MediaKind) =>
        useChosen && chosen[kind] ? { deviceId: { ideal: chosen[kind] } } : undefined;
      return createLocalTracks({
        audio: kinds.includes('microphone') && { ...AUDIO, ...device('microphone') },
        video: kinds.includes('camera') && { ...VIDEO, ...device('camera') },
      });
    };
    const tracks = await request(true).catch((error: unknown) => {
      if (error instanceof Error && error.name === 'OverconstrainedError') return request(false);
      throw error;
    });
    for (const created of tracks) {
      const track = created as OwnTrack;
      if (opened !== session) {
        track.stop();
        continue;
      }
      const kind = track.kind === Track.Kind.Audio ? 'microphone' : 'camera';
      track.on(TrackEvent.Restarted, () => {
        // LiveKit can also start a track again that is not ours any more.
        if (state[kind].track === track) showOn(kind, track);
        else track.stop();
      });
      track.on(TrackEvent.Ended, () => void showLost(kind, track));
      showOn(kind, track);
    }
  };

  /** Together first, so the browser asks once. Then one by one, so each device has its own result. */
  const acquire = async (kinds: MediaKind[], opened: number) => {
    if (kinds.length > 1) {
      try {
        return await create(kinds, opened);
      } catch {
        // Asked again below.
      }
    }
    for (const kind of kinds) {
      if (opened !== session) return;
      try {
        await create([kind], opened);
      } catch (error) {
        await showFailure(kind, error, opened);
      }
    }
  };

  const restart = async (kind: MediaKind, deviceId?: ConstrainDOMString) => {
    if (kind === 'camera') await state.camera.track?.restartTrack({ ...VIDEO, deviceId });
    else await state.microphone.track?.restartTrack({ ...AUDIO, deviceId });
  };

  /** Keeps the track object, because the room may have published it. */
  const renew = async (kind: MediaKind, track: OwnTrack, opened: number) => {
    const deviceId = chosen[kind] ?? state[kind].deviceId;
    try {
      // LiveKit mutes a track that it could not start again.
      if (track.isMuted) await track.unmute();
      else await restart(kind, deviceId ? { ideal: deviceId } : undefined);
      if (opened === session) showOn(kind, track);
    } catch (error) {
      await showFailure(kind, error, opened);
    }
  };

  /** One request at a time for each device. */
  const request = (kinds: MediaKind[], run: (opened: number) => Promise<void>) => {
    const opened = session;
    kinds.forEach(showAsking);
    const running = run(opened).finally(() => {
      if (opened === session) kinds.forEach((kind) => pending.delete(kind));
    });
    kinds.forEach((kind) => pending.set(kind, running));
    return running;
  };

  /** Stopped by the room or by us. A track that only ended can start again as the same object. */
  const getUsableTrack = (kind: MediaKind) => {
    const { track } = state[kind];
    return track && !track.isStopped ? track : null;
  };

  /** A camera that the candidate turned off has an ended track, and that is fine. */
  const isWorking = (kind: MediaKind) => {
    const track = getUsableTrack(kind);
    if (!track || state[kind].status !== 'on') return false;
    return track.isMuted || track.mediaStreamTrack.readyState === 'live';
  };

  const start = (kinds: MediaKind[]) => {
    const running = kinds.flatMap((kind) => pending.get(kind) ?? []);
    kinds.filter((kind) => pending.has(kind)).forEach(showAsking);
    const idle = kinds.filter((kind) => !pending.has(kind));
    const isNew = (kind: MediaKind) => !getUsableTrack(kind);
    const added = idle.filter(isNew);
    if (added.length > 0) running.push(request(added, (opened) => acquire(added, opened)));
    for (const kind of idle) {
      const track = getUsableTrack(kind);
      if (track && !added.includes(kind)) running.push(request([kind], (opened) => renew(kind, track, opened)));
    }
    return Promise.all(running);
  };

  return {
    subscribe: (onChange) => {
      listeners.add(onChange);
      return () => listeners.delete(onChange);
    },
    getState: () => state,

    open: async ({ camera }) => {
      startAudio();
      const kinds: MediaKind[] = camera ? ['microphone', 'camera'] : ['microphone'];
      await start(kinds.filter((kind) => !isWorking(kind)));
    },

    retry: async (kind) => {
      startAudio();
      await start([kind]);
    },

    choose: async (kind, deviceId) => {
      startAudio();
      const opened = session;
      await pending.get(kind);
      if (opened !== session) return;
      const before = state[kind].deviceId;
      chosen[kind] = deviceId;
      const track = getUsableTrack(kind);
      if (!track) {
        await start([kind]);
        return;
      }
      if (track.isMuted) {
        // Used when the candidate turns it on again.
        await track.setDeviceId({ exact: deviceId });
        if (opened === session) set(kind, { deviceId });
        return;
      }
      await request([kind], async () => {
        try {
          await restart(kind, { exact: deviceId });
        } catch {
          if (opened !== session) return;
          // It is gone or busy, and the old one is already stopped. Go back to it.
          if (before) chosen[kind] = before;
          else delete chosen[kind];
          await renew(kind, track, opened);
        }
      });
    },

    readLevel: () => {
      if (!source || !analyser || context?.state !== 'running') return ALMOST_ZERO;
      analyser.getFloatTimeDomainData(samples);
      let sum = 0;
      for (const sample of samples) sum += sample * sample;
      if (sum === 0) return 0;
      const decibels = 10 * Math.log10(sum / samples.length);
      return Math.min(1, Math.max(ALMOST_ZERO, (decibels - QUIET_DB) / (LOUD_DB - QUIET_DB)));
    },

    playTestSound: async () => {
      startAudio();
      const opened = session;
      const output = context;
      if (!output) throw new Error('No sound in this browser');
      // Some browsers never answer when they do not allow sound.
      await Promise.race([output.resume().catch(() => undefined), wait(1000)]);
      const startsAt = output.currentTime;
      if (output.state === 'running') {
        TONES.forEach((frequency, index) => {
          const at = startsAt + TONE_DELAY + index * TONE.every;
          const tone = output.createOscillator();
          const volume = output.createGain();
          tone.frequency.value = frequency;
          // Rises and falls softly. A sudden start is a click.
          volume.gain.setValueAtTime(0.0001, at);
          volume.gain.exponentialRampToValueAtTime(TONE_VOLUME, at + TONE.rise);
          volume.gain.setValueAtTime(TONE_VOLUME, at + TONE.hold);
          volume.gain.exponentialRampToValueAtTime(0.0001, at + TONE.length);
          tone.connect(volume).connect(output.destination);
          tone.start(at);
          tone.stop(at + TONE.length);
        });
        await wait(TONES_LENGTH * 1000 + 100);
      }
      // Closed meanwhile, so nobody waits for the answer.
      if (opened !== session) return;
      // After a change of the output, or a phone call, a context can say "running" while its clock stands still.
      if (output.currentTime - startsAt < TONES_LENGTH / 2) {
        if (context === output) {
          stopAudio();
          startAudio();
        }
        throw new Error('The sound did not play');
      }
    },

    close: () => {
      session += 1;
      pending.clear();
      timers.forEach((timer) => clearTimeout(timer));
      timers.clear();
      const { microphone, camera } = state;
      state = INITIAL_MEDIA_STATE;
      microphone.track?.stop();
      camera.track?.stop();
      stopAudio();
      listeners.forEach((onChange) => onChange());
    },
  };
}
