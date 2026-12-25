'use client';

import { useRef } from 'react';

import { useAnimateInView } from '@/lib/motion/useAnimateInView';
import { cn } from '@/lib/utils';

type ProgressBarProps = {
  /** 0 to 100. */
  value: number;
  /** What the bar measures, for screen readers. */
  label: string;
  className?: string;
};

/** Grows once when it comes into view. The track turns white inside a tinted Panel. */
export function ProgressBar({ value, label, className }: ProgressBarProps) {
  const percent = Math.round(Math.min(100, Math.max(0, value)));
  const fillRef = useRef<HTMLDivElement>(null);
  useAnimateInView(fillRef, { scaleX: 0, transformOrigin: 'left center', duration: 0.7 }, 'transform,transformOrigin');
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={percent}
      className={cn(
        'h-3.5 w-full min-w-0 overflow-hidden rounded-full bg-border group-data-tinted/panel:bg-background',
        className,
      )}
    >
      <div
        ref={fillRef}
        className="h-full rounded-full bg-primary transition-[width] duration-300 motion-reduce:transition-none"
        style={{ width: `${percent}%` }}
      />
    </div>
  );
}
