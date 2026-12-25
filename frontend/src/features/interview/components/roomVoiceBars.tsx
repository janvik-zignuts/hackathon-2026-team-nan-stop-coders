'use client';

import { useEffect, useEffectEvent, useRef } from 'react';

import { prefersReducedMotion } from '@/lib/motion/gsap';

// The five bars of the logo: how far each one is moved, and how strongly it follows the voice.
const BARS = [
  { y: -3, reach: 0.7 },
  { y: 0, reach: 1 },
  { y: 3, reach: 1.25 },
  { y: 0, reach: 0.9 },
  { y: -3, reach: 0.6 },
];
const QUIET = 0.35;
/** How much of the way to the new volume the bars go in one frame. */
const FOLLOW = 0.35;

/** The bars follow the voice while `isMoving`, and stand still otherwise. */
export function RoomVoiceBars({ isMoving, readLevel }: { isMoving: boolean; readLevel: () => number }) {
  const ref = useRef<HTMLSpanElement>(null);
  const read = useEffectEvent(() => readLevel());

  useEffect(() => {
    const bars = [...(ref.current?.children ?? [])] as HTMLElement[];
    if (!isMoving || prefersReducedMotion()) return;
    let level = 0;
    let frame = 0;
    const draw = () => {
      // Speech is mostly below a quarter of the full volume. The root makes that visible.
      level += (Math.sqrt(Math.min(1, Math.max(0, read()))) - level) * FOLLOW;
      bars.forEach((bar, index) => {
        bar.style.transform = `scaleY(${QUIET + level * BARS[index].reach})`;
      });
      frame = requestAnimationFrame(draw);
    };
    frame = requestAnimationFrame(draw);
    return () => {
      cancelAnimationFrame(frame);
      bars.forEach((bar) => bar.style.removeProperty('transform'));
    };
  }, [isMoving]);

  return (
    <span ref={ref} aria-hidden className="flex h-5 items-center gap-0.75">
      {BARS.map(({ y }, index) => (
        <span key={index} className="h-3 w-1 rounded-full bg-current" style={{ translate: `0 ${y}px` }} />
      ))}
    </span>
  );
}
