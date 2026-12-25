'use client';

import { useRef } from 'react';

import { useAnimateInView } from '@/lib/motion/useAnimateInView';
import { cn } from '@/lib/utils';

type ScoreRingProps = {
  /** How much of the ring is filled, 0 to 100. */
  percent: number;
  /** Large text in the middle. */
  value: string | number;
  /** Small text under it, such as "of 100". */
  caption: string;
  /** The whole meaning in words, for screen readers. */
  label: string;
  /** In pixels. */
  size?: number;
  className?: string;
};

/** The ring draws itself once when it comes into view. */
export function ScoreRing({ percent, value, caption, label, size = 148, className }: ScoreRingProps) {
  const arcRef = useRef<SVGCircleElement>(null);
  const arc = Math.min(100, percent);
  useAnimateInView(arcRef, { strokeDashoffset: arc, duration: 1.1 }, 'strokeDashoffset');

  return (
    <svg
      role="img"
      aria-label={label}
      width={size}
      height={size}
      viewBox="0 0 168 168"
      className={cn('shrink-0 rounded-full bg-background', className)}
    >
      <circle cx="84" cy="84" r="70" fill="none" strokeWidth="16" className="stroke-border" />
      {percent > 0 && (
        <circle
          ref={arcRef}
          cx="84"
          cy="84"
          r="70"
          pathLength="100"
          fill="none"
          strokeWidth="16"
          strokeLinecap="round"
          strokeDasharray={`${arc} 100`}
          transform="rotate(-90 84 84)"
          className="stroke-primary transition-[stroke-dasharray] duration-300 motion-reduce:transition-none"
        />
      )}
      <text x="84" y="90" textAnchor="middle" className="fill-foreground text-[42px] font-extrabold tabular-nums">
        {value}
      </text>
      <text x="84" y="112" textAnchor="middle" className="fill-muted-foreground text-[15px]">
        {caption}
      </text>
    </svg>
  );
}
