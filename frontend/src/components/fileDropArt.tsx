import { useId } from 'react';

import { cn } from '@/lib/utils';

/** The text of the page. */
const LINES = [
  { y: 22, width: 44 },
  { y: 36, width: 36 },
  { y: 50, width: 44 },
  { y: 64, width: 28 },
  { y: 78, width: 40 },
];

/** The details beside the page. */
const TAGS = [
  { y: 18, width: 32, className: 'fill-sun' },
  { y: 44, width: 24, className: 'fill-primary [animation-delay:300ms]' },
  { y: 70, width: 32, className: 'fill-coral [animation-delay:600ms]' },
];

const SPARKLES = [
  { x: 78, y: 7, className: 'fill-coral' },
  { x: 108, y: 60, className: 'fill-sun [animation-delay:600ms]' },
];

const textLines = LINES.map(({ y, width }) => <rect key={y} x="16" y={y} width={width} height="6" rx="3" />);

/**
 * The picture of `FileDrop`. While a file is being read, a beam moves over the page, the text under it lights up and
 * details come out of the page. Decoration only: the text of `FileDrop` says what happens. Still with reduced motion.
 */
export function FileDropArt({ isReading = false }: { isReading?: boolean }) {
  const beamId = useId();
  const scan = isReading && 'motion-safe:animate-scan';

  return (
    <svg
      aria-hidden
      viewBox="0 0 116 104"
      className={cn(
        'h-auto max-w-full shrink-0 transition-[width] duration-300 motion-reduce:transition-none',
        isReading ? 'w-40' : 'w-29',
      )}
    >
      {TAGS.map(({ y, width, className }) => (
        <rect
          key={y}
          x="82"
          y={y}
          width={width}
          height="14"
          rx="5"
          className={cn(className, isReading && 'motion-safe:animate-found')}
        />
      ))}
      <rect x="4" y="6" width="68" height="92" rx="12" strokeWidth="3" className="fill-background stroke-primary" />
      <g className="fill-border">{textLines}</g>
      {isReading && (
        <>
          <clipPath id={beamId}>
            <rect x="6" y="9" width="64" height="24" className={cn(scan)} />
          </clipPath>
          <rect x="6" y="9" width="64" height="24" className={cn('fill-coral-soft opacity-60', scan)} />
          <g clipPath={`url(#${beamId})`} className="fill-primary">
            {textLines}
          </g>
          {SPARKLES.map(({ x, y, className }) => (
            <path
              key={y}
              d={`M${x} ${y - 6}q1 5 6 6q-5 1-6 6q-1-5-6-6q5-1 6-6z`}
              className={cn('origin-center [transform-box:fill-box] motion-safe:animate-twinkle', className)}
            />
          ))}
        </>
      )}
      <rect x="0" y="18" width="76" height="6" rx="3" className={cn('fill-coral', scan)} />
    </svg>
  );
}
