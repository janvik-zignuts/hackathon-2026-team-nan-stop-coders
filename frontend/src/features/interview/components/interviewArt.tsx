import type { CSSProperties } from 'react';

import { Interviewer } from '@/components/interviewer';
import { cn } from '@/lib/utils';

import { FACES } from '../format';
import type { InterviewerRole } from '../types';

const BACKGROUNDS: Record<InterviewerRole, string> = {
  hr: 'fill-coral-soft',
  domain: 'fill-secondary',
  manager: 'fill-sun-soft',
  technical: 'fill-muted',
  culture: 'fill-sun-soft',
};

const SEATS = [
  { role: 'hr', center: 70 },
  { role: 'domain', center: 200 },
  { role: 'manager', center: 330 },
] as const;

// The voice in the speech bubble.
const VOICE = [
  { x: 176, y: 18, height: 14 },
  { x: 186, y: 13, height: 24 },
  { x: 196, y: 10, height: 30 },
  { x: 206, y: 14, height: 22 },
  { x: 216, y: 19, height: 12 },
];

/** Interviewers take their seats once, and the voice stops after 3 seconds. For a teal background. */
export function InterviewersAtTable({ className }: { className?: string }) {
  return (
    <svg
      role="img"
      aria-label="AI interviewers at a table"
      viewBox="0 0 400 230"
      className={cn('h-auto w-full', className)}
    >
      <rect className="fill-sun" x={150} y={4} width={100} height={42} rx={21} />
      <path className="fill-sun" d="M192 44h20l-14 14z" />
      <g className="fill-sun-foreground">
        {VOICE.map(({ x, y, height }, index) => (
          <rect
            key={x}
            x={x}
            y={y}
            width={5}
            height={height}
            rx={2.5}
            className="origin-center [transform-box:fill-box] motion-safe:animate-voice"
            // An even number of turns ends at the full height.
            style={{ animationDelay: `${index * 0.1}s`, animationIterationCount: 2 }}
          />
        ))}
      </g>
      {SEATS.map(({ role, center }, index) => (
        <g key={role}>
          <circle className={BACKGROUNDS[role]} cx={center} cy={122} r={54} />
          <svg x={center - 54} y={62} width={108} height={118} viewBox="0 0 120 124">
            <g className="motion-safe:animate-take-seat" style={{ animationDelay: `${index * 140}ms` }}>
              <Interviewer id={FACES[role]} />
            </g>
          </svg>
        </g>
      ))}
      <path className="fill-primary-hover" d="M0 230c0-40 30-60 60-60h280c30 0 60 20 60 60z" />
      {SEATS.map(({ role, center }) => (
        <rect key={role} className="fill-secondary" x={center - 27} y={184} width={54} height={8} rx={4} />
      ))}
    </svg>
  );
}

/** The round portrait of one interviewer. Decoration: put the name beside it. */
export function InterviewerFace({
  role,
  className,
  style,
}: {
  role: InterviewerRole;
  className?: string;
  style?: CSSProperties;
}) {
  return (
    <svg aria-hidden viewBox="0 0 120 120" style={style} className={cn('size-14 shrink-0 rounded-full', className)}>
      <rect className={BACKGROUNDS[role]} width={120} height={120} />
      <Interviewer id={FACES[role]} />
    </svg>
  );
}

/** The tick draws itself and the interviewers appear beside each other. Plays once, in under 2 seconds. */
export function CelebrationArt() {
  return (
    <div aria-hidden className="flex flex-col items-center">
      <svg viewBox="0 0 200 180" className="h-auto w-50 duration-500 zoom-in-85 motion-safe:animate-in">
        <circle className="fill-coral" cx={24} cy={46} r={10} />
        <rect className="fill-sun" x={162} y={24} width={20} height={20} rx={6} />
        <circle className="fill-secondary" cx={180} cy={120} r={8} />
        <rect className="fill-sun" x={10} y={118} width={16} height={16} rx={5} />
        <circle className="fill-primary" cx={100} cy={90} r={66} />
        {/* A transition from `starting:` and not keyframes: a browser without it shows the finished tick. */}
        <path
          d="m70 92 21 21 40-44"
          pathLength={100}
          fill="none"
          strokeWidth={13}
          strokeLinecap="round"
          strokeLinejoin="round"
          className="stroke-primary-foreground [stroke-dasharray:100] [stroke-dashoffset:0] motion-safe:transition-[stroke-dashoffset] motion-safe:delay-200 motion-safe:duration-1000 motion-safe:ease-out motion-safe:starting:[stroke-dashoffset:100]"
        />
      </svg>
      <div className="-mt-6 flex -space-x-2">
        {SEATS.map(({ role }, index) => (
          <InterviewerFace
            key={role}
            role={role}
            className="border-4 border-background duration-500 fade-in-0 slide-in-from-bottom-4 motion-safe:animate-in"
            style={{ animationDelay: `${500 + index * 120}ms`, animationFillMode: 'backwards' }}
          />
        ))}
      </div>
    </div>
  );
}
