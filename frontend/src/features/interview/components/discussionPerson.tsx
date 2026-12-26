import type { CSSProperties } from 'react';

import { cn } from '@/lib/utils';

import type { DiscussionLook } from '../discussion/discuss3d';

type Drawing = { hair: 'long' | 'short' | 'bun'; hasBeard?: boolean; hasGlasses?: boolean; background: string };

const DRAWINGS: Record<DiscussionLook, Drawing> = {
  nandini: { hair: 'long', background: 'fill-sun-soft' },
  ishaan: { hair: 'short', hasBeard: true, background: 'fill-secondary' },
  arjun: { hair: 'short', background: 'fill-coral-soft' },
  farhan: { hair: 'short', background: 'fill-secondary' },
  kavya: { hair: 'bun', hasGlasses: true, background: 'fill-coral-soft' },
  dev: { hair: 'short', background: 'fill-sun-soft' },
  sana: { hair: 'long', background: 'fill-secondary' },
};

type DiscussionPersonProps = { look: DiscussionLook; className?: string };

/** One person of the group discussion on their own background. It fills its box. Decoration: put the name beside it. */
export function DiscussionPerson({ look, className }: DiscussionPersonProps) {
  const { hair, hasBeard, hasGlasses, background } = DRAWINGS[look];
  const colors = {
    '--hair': `var(--art-${look}-hair)`,
    '--skin': `var(--art-${look}-skin)`,
    '--neck': `var(--art-${look}-neck)`,
    '--top': `var(--art-${look}-top)`,
  } as CSSProperties;
  return (
    <svg
      aria-hidden
      viewBox="0 0 120 120"
      preserveAspectRatio="xMidYMid slice"
      style={colors}
      className={cn('size-full', className)}
    >
      {/* Wider than the drawing, for a box that is not square. */}
      <rect x={-240} y={-240} width={600} height={600} className={background} />
      {hair === 'long' && (
        <path className="fill-(--hair)" d="M31 66c0-26 10-42 29-42s29 16 29 42v24q-29 10-58 0z" />
      )}
      {hair === 'bun' && <circle className="fill-(--hair)" cx={60} cy={22} r={11} />}
      <path className="fill-(--top)" d="M14 124c2-24 18-33 46-33s44 9 46 33z" />
      <rect className="fill-(--neck)" x={51} y={74} width={18} height={24} rx={9} />
      <ellipse className="fill-(--skin)" cx={60} cy={58} rx={21} ry={24} />
      {hasBeard && <path className="fill-(--hair)" d="M38 62c1 16 9 22 22 22s21-6 22-22c-4 6-8 5-22 5s-18 1-22-5z" />}
      {hair === 'long' && (
        <path
          className="fill-(--hair)"
          d="M37 56c0-18 10-28 24-28 13 0 21 10 21 26-12-1-20-6-25-14-4 9-11 14-20 16z"
        />
      )}
      {hair === 'short' && (
        <path
          className="fill-(--hair)"
          d="M37 54c-2-18 9-28 24-28 16 0 24 10 22 28-3-8-6-12-12-12-8 0-10 2-18 1-8-1-13 3-16 11z"
        />
      )}
      {hair === 'bun' && (
        <path className="fill-(--hair)" d="M37 60c-2-20 8-32 23-32s25 12 23 32c-3-12-9-19-23-19s-20 7-23 19z" />
      )}
      <g className="fill-foreground">
        <circle cx={52} cy={58} r={2.6} />
        <circle cx={68} cy={58} r={2.6} />
      </g>
      {hasGlasses && (
        <g fill="none" strokeWidth={2.4} className="stroke-foreground">
          <circle cx={51} cy={58} r={7.5} />
          <circle cx={69} cy={58} r={7.5} />
          <path d="M58.500 57h3" />
        </g>
      )}
      <path
        d="M54 71q6 4 12 0"
        fill="none"
        strokeWidth={2.6}
        strokeLinecap="round"
        className={hasBeard ? 'stroke-(--art-mouth-light)' : 'stroke-(--art-mouth)'}
      />
    </svg>
  );
}
