import type { LocalAudioTrack } from 'livekit-client';
import { useEffect, useEffectEvent, useState } from 'react';

/** Volume (RMS) above which someone probably speaks. */
const LOUD = 0.03;
const TALKING_MS = 700;
const TELL_EVERY_MS = 20_000;
const CHECK_MS = 100;
const HINT_MS = 6000;

type MutedTalkOptions = {
  track: LocalAudioTrack | null;
  /** The microphone is off by the candidate's own wish, and the others would listen. */
  isOn: boolean;
  /** The others are heard now. Without headphones their voices reach the microphone, so nothing counts. */
  isNoisy: boolean;
  onTalk: () => void;
};

/**
 * True for a moment when the candidate speaks while the microphone is off. A copy of the track is measured on this
 * page and never sent. The microphone itself stays off: only the candidate turns it on.
 */
export function useMutedTalk({ track, isOn, isNoisy, onTalk }: MutedTalkOptions): boolean {
  const [isHeard, setIsHeard] = useState(false);
  const canCount = useEffectEvent(() => !isNoisy);
  const tell = useEffectEvent(onTalk);

  useEffect(() => {
    const original = track?.mediaStreamTrack;
    if (!isOn || !original || original.readyState === 'ended') return;
    const copy = original.clone();
    copy.enabled = true;
    const context = new AudioContext();
    // Muting was a click, so the browser allows it. If not, there is no hint, and the reminder still comes.
    context.resume().catch(() => undefined);
    const analyser = context.createAnalyser();
    analyser.fftSize = 1024;
    context.createMediaStreamSource(new MediaStream([copy])).connect(analyser);
    const samples = new Float32Array(analyser.fftSize);
    let loudMs = 0;
    let toldAt = -TELL_EVERY_MS;
    let hintTimer: ReturnType<typeof setTimeout> | undefined;

    const timer = setInterval(() => {
      if (!canCount()) {
        loudMs = 0;
        return;
      }
      analyser.getFloatTimeDomainData(samples);
      const volume = Math.sqrt(samples.reduce((sum, sample) => sum + sample * sample, 0) / samples.length);
      loudMs = volume > LOUD ? loudMs + CHECK_MS : Math.max(0, loudMs - CHECK_MS / 2);
      if (loudMs < TALKING_MS || performance.now() - toldAt < TELL_EVERY_MS) return;
      toldAt = performance.now();
      loudMs = 0;
      setIsHeard(true);
      clearTimeout(hintTimer);
      hintTimer = setTimeout(() => setIsHeard(false), HINT_MS);
      tell();
    }, CHECK_MS);

    return () => {
      clearInterval(timer);
      clearTimeout(hintTimer);
      setIsHeard(false);
      copy.stop();
      void context.close().catch(() => undefined);
    };
  }, [track, isOn]);

  return isOn && isHeard;
}
