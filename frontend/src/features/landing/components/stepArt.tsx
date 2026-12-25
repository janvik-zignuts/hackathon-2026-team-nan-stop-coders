/** Pictures for the steps, from the design. Decoration, so they have no text. */
export function ResumeArt() {
  return (
    <svg aria-hidden width={116} height={104} viewBox="0 0 116 104">
      <rect className="fill-background stroke-primary" x={4} y={6} width={68} height={92} rx={12} strokeWidth={3} />
      <g className="fill-border">
        <rect x={16} y={22} width={44} height={6} rx={3} />
        <rect x={16} y={36} width={36} height={6} rx={3} />
        <rect x={16} y={50} width={44} height={6} rx={3} />
        <rect x={16} y={64} width={28} height={6} rx={3} />
        <rect x={16} y={78} width={40} height={6} rx={3} />
      </g>
      <rect className="fill-coral" data-motion="scan" x={0} y={18} width={76} height={6} rx={3} />
      <g data-motion="bob">
        <rect className="fill-sun" x={82} y={18} width={32} height={14} rx={5} />
        <rect className="fill-primary" x={82} y={44} width={24} height={14} rx={5} />
        <rect className="fill-coral" x={82} y={70} width={32} height={14} rx={5} />
      </g>
    </svg>
  );
}

export function RoundsArt() {
  return (
    <svg data-motion="pop" aria-hidden width={116} height={116} viewBox="0 0 120 120">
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
    </svg>
  );
}

export function InviteArt() {
  return (
    <svg aria-hidden width={112} height={92} viewBox="0 0 112 92">
      <rect className="fill-primary" x={8} y={30} width={96} height={58} rx={12} />
      <g data-motion="bob">
        <rect className="fill-background" x={22} y={6} width={68} height={50} rx={8} />
        <rect className="fill-coral" x={32} y={18} width={36} height={6} rx={3} />
        <rect className="fill-border" x={32} y={30} width={48} height={6} rx={3} />
      </g>
      <path className="fill-primary-hover" d="M8 42l48 28 48-28v34a12 12 0 0 1-12 12H20A12 12 0 0 1 8 76z" />
    </svg>
  );
}
