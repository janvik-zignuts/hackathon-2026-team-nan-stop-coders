import { createAudioAnalyser, type RemoteAudioTrack } from 'livekit-client';
import { useCallback, useEffect, useRef } from 'react';

const SAMPLES = 512;
/** Voices use only a part of the range. */
const GAIN = 2;

/** Reads the volume of a voice, from 0 to 1, without React state. 0 when the browser cannot measure it. */
export function useVoiceLevel(track: RemoteAudioTrack | null): () => number {
  const read = useRef<(() => number) | null>(null);

  useEffect(() => {
    if (!track) return;
    let analysis: ReturnType<typeof createAudioAnalyser>;
    try {
      // Listens beside the element that plays the sound, so it cannot make it silent.
      analysis = createAudioAnalyser(track, { fftSize: SAMPLES });
    } catch {
      return;
    }
    const samples = new Float32Array(SAMPLES);
    read.current = () => {
      analysis.analyser.getFloatTimeDomainData(samples);
      let sum = 0;
      for (const sample of samples) sum += sample * sample;
      return Math.min(1, Math.sqrt(sum / SAMPLES) * GAIN);
    };
    return () => {
      read.current = null;
      analysis.cleanup().catch(() => undefined);
    };
  }, [track]);

  // Stable, because it is read on every animation frame.
  return useCallback(() => read.current?.() ?? 0, []);
}
