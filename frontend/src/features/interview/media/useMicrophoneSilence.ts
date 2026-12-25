import { useEffect, useState } from 'react';

import type { MediaStore } from '../types';
import { useMedia } from './useMedia';

const SILENT_MS = 5000;
const CHECK_MS = 250;
/** A longer gap between two checks means that the page slept, so nothing was measured. */
const GAP_MS = 1500;

/** True when the microphone is on but delivers nothing at all. Even a quiet room has some noise. */
export function useMicrophoneSilence(store: MediaStore, isListening: boolean): boolean {
  const { status, track } = useMedia(store).microphone;
  const isOn = status === 'on';
  const [isSilent, setIsSilent] = useState(false);

  useEffect(() => {
    if (!isOn) return;
    let silentSince = performance.now();
    let checkedAt = silentSince;
    const timer = setInterval(() => {
      const now = performance.now();
      const hasSlept = document.hidden || now - checkedAt > GAP_MS;
      checkedAt = now;
      if (store.readLevel() > 0 || track?.isMuted) {
        silentSince = now;
        setIsSilent(false);
      } else if (hasSlept || !isListening) {
        silentSince = now;
      } else if (now - silentSince >= SILENT_MS) {
        setIsSilent(true);
      }
    }, CHECK_MS);
    return () => clearInterval(timer);
  }, [store, track, isOn, isListening]);

  return isOn && isSilent;
}
