'use client';

import { useEffect, useEffectEvent, useRef } from 'react';

import type { MediaStore } from '../types';
import { createVoiceScale } from './voiceScale';

/** In pixels. The ends are round, so a bar without sound is a dot. */
const BAR = { width: 4, step: 9 };
/** How long a sound needs from one bar to the next, on its way from the middle to the edges. */
const TRAVEL_MS = 40;
const VOICE_LEVEL = 0.3;
/** A click or a door is shorter than this. */
const VOICE_MS = 250;

type VoiceBarsProps = {
  media: MediaStore;
  /** While the microphone is off, nothing is heard. */
  isPaused: boolean;
  onVoice: () => void;
};

/**
 * The candidate's voice as a wave: the volume now is in the middle, and moves out to both sides. A canvas, because
 * it draws about fifty bars for each frame. With reduced motion nothing
 * travels: the whole wave grows and shrinks with the voice, because it answers whether the microphone works.
 */
export function VoiceBars({ media, isPaused, onVoice }: VoiceBarsProps) {
  const ref = useRef<HTMLCanvasElement>(null);
  const heard = useEffectEvent(onVoice);

  useEffect(() => {
    const canvas = ref.current;
    const context = canvas?.getContext('2d');
    if (!canvas || !context) return;
    const stillness = window.matchMedia('(prefers-reduced-motion: reduce)');
    const scale = createVoiceScale();
    /** Heights from 0 to 1: the newest first, one for each bar from the middle to an edge. */
    let levels: number[] = [];
    let shown: number[] = [];
    let width = 0;
    let height = 0;

    const fit = () => {
      width = canvas.clientWidth;
      height = canvas.clientHeight;
      canvas.width = Math.round(width * devicePixelRatio);
      canvas.height = Math.round(height * devicePixelRatio);
      const count = Math.max(1, Math.floor((width - BAR.width) / 2 / BAR.step) + 1);
      levels = Array.from({ length: count }, (_, index) => levels[index] ?? 0);
      shown = Array.from({ length: count }, (_, index) => shown[index] ?? 0);
      // Changing the size of a canvas clears all of this.
      context.scale(devicePixelRatio, devicePixelRatio);
      context.lineWidth = BAR.width;
      context.lineCap = 'round';
      // The token behind `text-primary`
      context.strokeStyle = getComputedStyle(canvas).color;
    };

    const paint = () => {
      context.clearRect(0, 0, width, height);
      shown.forEach((level, index) => {
        const distance = index / shown.length;
        const half = (level * (1 - distance * 0.5) * (height - BAR.width)) / 2;
        context.globalAlpha = 1 - distance * 0.65;
        context.beginPath();
        for (const x of index === 0 ? [width / 2] : [width / 2 - index * BAR.step, width / 2 + index * BAR.step]) {
          // Never empty, or some browsers leave out the round ends.
          context.moveTo(x, height / 2 - half - 0.01);
          context.lineTo(x, height / 2 + half + 0.01);
        }
        context.stroke();
      });
    };

    let voiceMs = 0;
    let travelledMs = 0;
    let loudest = 0;
    let lastAt = performance.now();
    let frame = 0;
    const draw = (now: number) => {
      const level = isPaused ? 0 : media.readLevel();
      // Frames stop on a hidden page, and that time was not heard.
      const passed = Math.min(now - lastAt, 50);
      lastAt = now;
      if (level > VOICE_LEVEL) voiceMs += passed;
      if (voiceMs >= VOICE_MS) {
        voiceMs = 0;
        heard();
      }

      loudest = Math.max(loudest, scale(level, passed));
      travelledMs += passed;
      if (travelledMs >= TRAVEL_MS) {
        travelledMs %= TRAVEL_MS;
        const newest = loudest;
        levels = stillness.matches ? levels.map(() => newest) : [newest, ...levels.slice(0, -1)];
        loudest = 0;
      }
      // The same speed on every screen, also on one with 120 frames in a second.
      const share = 1 - Math.exp(-passed / (stillness.matches ? 200 : 45));
      shown = shown.map((earlier, index) => earlier + (levels[index] - earlier) * share);
      paint();
      frame = requestAnimationFrame(draw);
    };

    // Also runs once at the start.
    const observer = new ResizeObserver(() => {
      fit();
      paint();
    });
    observer.observe(canvas);
    frame = requestAnimationFrame(draw);
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
    };
  }, [media, isPaused]);

  return <canvas ref={ref} aria-hidden className="block h-20 w-full max-w-md text-primary" />;
}
