import type { CSSProperties } from 'react';

import { cn } from '@/lib/utils';

// Five voice bars that form a V. `start` is how far each one is from its place when the animation begins.
const BARS = [
  { x: 1, y: 2, start: 8 },
  { x: 10, y: 9, start: 1 },
  { x: 19, y: 16, start: -6 },
  { x: 28, y: 9, start: 1 },
  { x: 37, y: 2, start: 8 },
];
const MIDDLE = 2;

type LogoProps = {
  /** `onPrimary` is for teal areas. */
  tone?: 'default' | 'onPrimary';
  /** Set the size with a font size: the mark and the spacing follow it. */
  className?: string;
};

export function Logo({ tone = 'default', className }: LogoProps) {
  const isOnPrimary = tone === 'onPrimary';
  return (
    <span
      className={cn(
        'group/logo inline-flex items-center gap-[0.36em] text-[1.365rem] leading-none font-extrabold tracking-[-0.03em] whitespace-nowrap',
        isOnPrimary ? 'text-primary-foreground' : 'text-foreground',
        className,
      )}
    >
      <svg aria-hidden viewBox="0 0 44 40" className="h-[1.28em] w-auto shrink-0 overflow-visible">
        {BARS.map(({ x, y, start }, index) => (
          <rect
            key={x}
            x={x}
            y={y}
            width={6}
            height={22}
            rx={3}
            className={cn(
              'origin-center animate-logo-bar [transform-box:fill-box] motion-reduce:animate-none',
              // Hovering makes the bars speak, all together.
              'motion-safe:group-hover/logo:animate-logo-say motion-safe:group-hover/logo:[animation-delay:0ms]!',
              index === MIDDLE && (isOnPrimary ? 'fill-sun' : 'fill-logo-accent'),
              index !== MIDDLE && (isOnPrimary ? 'fill-primary-foreground' : 'fill-primary'),
            )}
            style={{ '--logo-bar-start': `${start}px`, animationDelay: `${index * 80}ms` } as CSSProperties}
          />
        ))}
      </svg>
      Verviq AI
    </span>
  );
}
