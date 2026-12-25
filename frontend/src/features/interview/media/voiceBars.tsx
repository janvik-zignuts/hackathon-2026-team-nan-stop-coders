'use client';

import { useEffect, useEffectEvent, useRef } from 'react';

import type { MediaStore } from '../types';

/** The five bars of the logo: how much each one moves, and where it stands. */
const BARS = [
  { share: 0.6, offset: '-translate-y-1.5' },
  { share: 0.85, offset: '' },
  { share: 1, offset: 'translate-y-1.5' },
  { share: 0.85, offset: '' },
  { share: 0.6, offset: '-translate-y-1.5' },
];
const REST = 0.2;
const VOICE_LEVEL = 0.3;
/** A click or a door is shorter than this. */
const VOICE_MS = 250;

type VoiceBarsProps = {
  media: MediaStore;
  /** While we play a sound, the microphone may hear that instead of the candidate. */
  isPaused: boolean;
  onVoice: () => void;
};

/** Moves with the candidate's voice. Without motion the bars stay still, and the voice is still noticed. */
export function VoiceBars({ media, isPaused, onVoice }: VoiceBarsProps) {
  const ref = useRef<HTMLDivElement>(null);
  const heard = useEffectEvent(onVoice);

  useEffect(() => {
    const bars = Array.from(ref.current?.querySelectorAll<HTMLElement>('[data-bar]') ?? []);
    const stillness = window.matchMedia('(prefers-reduced-motion: reduce)');
    let shown = 0;
    let voiceMs = 0;
    let lastAt = performance.now();
    let frame = 0;
    const draw = (now: number) => {
      const level = isPaused ? 0 : media.readLevel();
      // Frames stop on a hidden page, and that time was not heard.
      if (level > VOICE_LEVEL) voiceMs += Math.min(now - lastAt, 50);
      lastAt = now;
      if (voiceMs >= VOICE_MS) {
        voiceMs = 0;
        heard();
      }
      shown += ((stillness.matches ? 0 : level) - shown) * 0.3;
      bars.forEach((bar, index) => {
        bar.style.transform = `scaleY(${REST + (1 - REST) * shown * BARS[index].share})`;
      });
      frame = requestAnimationFrame(draw);
    };
    frame = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(frame);
  }, [media, isPaused]);

  return (
    <div ref={ref} aria-hidden className="flex h-20 items-center justify-center gap-2">
      {BARS.map(({ offset }, index) => (
        <span key={index} className={`h-16 w-3 ${offset}`}>
          <span data-bar className="block size-full rounded-full bg-primary" style={{ transform: `scaleY(${REST})` }} />
        </span>
      ))}
    </div>
  );
}
