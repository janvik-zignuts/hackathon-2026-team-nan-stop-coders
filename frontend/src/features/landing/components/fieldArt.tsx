import type { ReactNode } from 'react';

import type { FieldId } from '../content';

/** The picture for each field, from the design. Decoration, so it has no text. */
const ART: Record<FieldId, ReactNode> = {
  it: (
    <>
      <rect className="fill-foreground" x={12} y={22} width={96} height={72} rx={12} />
      <path className="fill-primary" d="M12 34a12 12 0 0 1 12-12h72a12 12 0 0 1 12 12v4H12z" />
      <circle className="fill-sun" cx={24} cy={30} r={3} />
      <circle className="fill-coral" cx={34} cy={30} r={3} />
      <g data-motion="bob">
        <path
          className="stroke-sun"
          d="m36 54-10 10 10 10M60 54l10 10-10 10M52 50l-8 28"
          fill="none"
          strokeWidth={5}
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </g>
      <rect className="fill-coral" x={78} y={58} width={18} height={6} rx={3} />
      <rect className="fill-background" x={78} y={70} width={12} height={6} rx={3} />
    </>
  ),
  management: (
    <>
      <path className="stroke-foreground" d="M60 44v20M28 78V64h64v14" fill="none" strokeWidth={5} />
      <g data-motion="bob">
        <circle className="fill-primary" cx={60} cy={30} r={18} />
        <path
          className="stroke-background"
          d="m52 30 6 6 11-12"
          fill="none"
          strokeWidth={5}
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </g>
      <circle className="fill-sun" cx={28} cy={90} r={14} />
      <circle className="fill-coral" cx={60} cy={90} r={14} />
      <circle className="fill-sun" cx={92} cy={90} r={14} />
      <path className="stroke-foreground" d="M60 64v14" strokeWidth={5} />
    </>
  ),
  law: (
    <>
      <rect className="fill-foreground" x={56} y={22} width={8} height={72} rx={4} />
      <rect className="fill-foreground" x={34} y={92} width={52} height={10} rx={5} />
      <g data-motion="tilt">
        <rect className="fill-primary" x={18} y={30} width={84} height={7} rx={3.5} />
        <path className="stroke-foreground" d="M24 36 10 66h28zM96 36 82 66h28z" fill="none" strokeWidth={3} />
        <path className="fill-sun" d="M8 66h32a16 12 0 0 1-32 0z" />
        <path className="fill-coral" d="M80 66h32a16 12 0 0 1-32 0z" />
      </g>
    </>
  ),
  commerce: (
    <>
      <rect className="fill-primary" x={14} y={26} width={58} height={76} rx={10} />
      <g className="fill-background">
        <rect x={24} y={40} width={38} height={6} rx={3} />
        <rect x={24} y={54} width={28} height={6} rx={3} />
        <rect x={24} y={68} width={34} height={6} rx={3} />
      </g>
      <g data-motion="bob">
        <circle className="fill-sun" cx={82} cy={68} r={26} />
        <path
          className="stroke-sun-foreground"
          d="M73 57h18M73 65h18M75 57c14 0 14 14 0 14l12 11"
          fill="none"
          strokeWidth={4}
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </g>
    </>
  ),
  marketing: (
    <>
      <g data-motion="tilt">
        <path className="fill-primary" d="M22 50h20l40-22v64L42 70H22a8 8 0 0 1-8-8v-4a8 8 0 0 1 8-8z" />
        <path className="fill-foreground" d="M34 70h16l5 26H42z" />
      </g>
      <g className="stroke-coral" fill="none" strokeWidth={6} strokeLinecap="round">
        <path d="M92 46a18 18 0 0 1 0 28" />
        <path d="M102 34a34 34 0 0 1 0 52" />
      </g>
      <circle className="fill-sun" cx={24} cy={26} r={8} />
    </>
  ),
  design: (
    <>
      <rect className="fill-sun" x={18} y={58} width={42} height={42} rx={10} />
      <circle className="fill-coral" cx={82} cy={78} r={22} />
      <path
        className="stroke-primary"
        data-motion="draw"
        strokeDasharray={100}
        pathLength={100}
        d="M22 46C40 8 70 56 98 22"
        fill="none"
        strokeWidth={6}
        strokeLinecap="round"
      />
      <g className="fill-background stroke-foreground" strokeWidth={4}>
        <rect x={15} y={39} width={14} height={14} rx={3} />
        <rect x={91} y={15} width={14} height={14} rx={3} />
      </g>
    </>
  ),
  engineering: (
    <>
      <g data-motion="spin">
        <g className="fill-primary">
          <circle cx={50} cy={54} r={28} />
          <rect x={43} y={16} width={14} height={76} rx={4} transform="rotate(0 50 54)" />
          <rect x={43} y={16} width={14} height={76} rx={4} transform="rotate(45 50 54)" />
          <rect x={43} y={16} width={14} height={76} rx={4} transform="rotate(90 50 54)" />
          <rect x={43} y={16} width={14} height={76} rx={4} transform="rotate(135 50 54)" />
        </g>
        <circle className="fill-background" cx={50} cy={54} r={12} />
      </g>
      <rect className="fill-sun" x={82} y={22} width={20} height={78} rx={6} />
      <g className="stroke-sun-foreground" strokeWidth={3}>
        <path d="M82 36h9M82 50h12M82 64h9M82 78h12" />
      </g>
    </>
  ),
  education: (
    <>
      <path className="fill-primary" d="M60 44C48 34 30 32 12 36v54c18-4 36-2 48 8z" />
      <path className="fill-coral" d="M60 44c12-10 30-12 48-8v54c-18-4-36-2-48 8z" />
      <g className="stroke-background" strokeWidth={4} strokeLinecap="round">
        <path d="M24 52q12-1 24 5M24 66q12-1 24 5" />
      </g>
      <g data-motion="bob">
        <path className="fill-foreground" d="m60 8 26 11-26 11-26-11z" />
        <path className="stroke-sun" d="M80 22v14" strokeWidth={5} strokeLinecap="round" />
      </g>
    </>
  ),
  healthcare: (
    <>
      <g data-motion="beat">
        <path className="fill-coral" d="M60 102C20 76 12 58 14 44c3-20 30-26 46-6 16-20 43-14 46 6 2 14-6 32-46 58z" />
      </g>
      <path
        className="stroke-foreground"
        data-motion="draw"
        strokeDasharray={100}
        pathLength={100}
        d="M14 62h24l8-18 14 36 10-24 6 6h30"
        fill="none"
        strokeWidth={5}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </>
  ),
};

export function FieldArt({ field, className }: { field: FieldId; className: string }) {
  return (
    <svg aria-hidden data-motion="pop" viewBox="0 0 120 120" className={className}>
      {ART[field]}
    </svg>
  );
}
