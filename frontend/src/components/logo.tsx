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
  /** Keeps the bars moving, for a loading screen. */
  isSpeaking?: boolean;
  /** Keeps the bars moving slowly, for a logo that stays on screen. */
  isIdle?: boolean;
  /** Styles the product name, for example to show the bars alone. */
  wordmarkClassName?: string;
  /** The bars keep moving. */
  isLive?: boolean;
};

export function Logo({
  tone = 'default',
  className,
  isSpeaking = false,
  isIdle = false,
  isLive = false,
  wordmarkClassName,
}: LogoProps) {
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
              'origin-center [transform-box:fill-box] motion-reduce:animate-none',
              // Speaking repeats until the loader goes; live rises then talks; idle moves slowly.
              // Otherwise the bars rise once, and speak on hover.
              isSpeaking && 'animate-logo-wave',
              !isSpeaking && isLive && 'animate-logo-live',
              !isSpeaking && !isLive && isIdle && 'animate-logo-idle',
              !isSpeaking &&
                !isLive &&
                !isIdle &&
                'animate-logo-bar motion-safe:group-hover/logo:animate-logo-say motion-safe:group-hover/logo:[animation-delay:0ms]!',
              index === MIDDLE && (isOnPrimary ? 'fill-sun' : 'fill-logo-accent'),
              index !== MIDDLE && (isOnPrimary ? 'fill-primary-foreground' : 'fill-primary'),
            )}
            style={
              {
                '--logo-bar-start': `${start}px`,
                // Live: the second delay starts the talking after the rise, one bar after another.
                animationDelay:
                  !isSpeaking && isLive
                    ? `${index * 80}ms, ${1100 + index * 150}ms`
                    : `${index * (!isSpeaking && isIdle ? 160 : 80)}ms`,
              } as CSSProperties
            }
          />
        ))}
      </svg>
      <span className={wordmarkClassName}>Verviq AI</span>
    </span>
  );
}
