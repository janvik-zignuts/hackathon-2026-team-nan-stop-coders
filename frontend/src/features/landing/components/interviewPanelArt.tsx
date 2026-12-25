import { Interviewer } from './interviewer';

const SEATS = [
  { id: 'anaya', center: 70, circle: 'fill-coral-soft' },
  { id: 'kabir', center: 200, circle: 'fill-secondary' },
  { id: 'ritu', center: 330, circle: 'fill-sun-soft' },
] as const;

/** The hero picture. The interviewers take their seats one after another when the page opens. */
export function InterviewPanelArt({ className }: { className?: string }) {
  return (
    <svg role="img" aria-label="Three AI interviewers sitting at a table" viewBox="0 0 400 230" className={className}>
      <rect className="fill-sun" x={150} y={4} width={100} height={42} rx={21} />
      <path className="fill-sun" d="M192 44h20l-14 14z" />
      <g className="fill-sun-foreground" data-motion="beat">
        <rect x={176} y={18} width={5} height={14} rx={2.5} />
        <rect x={186} y={13} width={5} height={24} rx={2.5} />
        <rect x={196} y={10} width={5} height={30} rx={2.5} />
        <rect x={206} y={14} width={5} height={22} rx={2.5} />
        <rect x={216} y={19} width={5} height={12} rx={2.5} />
      </g>
      {SEATS.map(({ id, center, circle }, index) => (
        <g key={id}>
          <circle className={circle} cx={center} cy={122} r={54} />
          {/* This svg clips at the table, so each person comes up from behind it. */}
          <svg x={center - 54} y={62} width={108} height={118} viewBox="0 0 120 124">
            {/* CSS and not GSAP: it starts with the first paint, before any JavaScript has loaded. */}
            <g className="motion-safe:animate-take-seat" style={{ animationDelay: `${index * 140}ms` }}>
              <Interviewer id={id} />
            </g>
          </svg>
        </g>
      ))}
      <path className="fill-primary-hover" d="M0 230c0-40 30-60 60-60h280c30 0 60 20 60 60z" />
      <rect className="fill-secondary" x={44} y={184} width={54} height={8} rx={4} />
      <rect className="fill-secondary" x={173} y={184} width={54} height={8} rx={4} />
      <rect className="fill-secondary" x={302} y={184} width={54} height={8} rx={4} />
    </svg>
  );
}
