import { Interviewer } from '@/components/interviewer';

const SEATS = [
  { id: 'anaya', center: 70, circle: 'fill-coral-soft', turnDelay: -3 },
  { id: 'kabir', center: 200, circle: 'fill-secondary', turnDelay: 0 },
  { id: 'ritu', center: 330, circle: 'fill-sun-soft', turnDelay: -6 },
] as const;

// The voice in the speech bubble.
const VOICE = [
  { x: 176, y: 18, height: 14 },
  { x: 186, y: 13, height: 24 },
  { x: 196, y: 10, height: 30 },
  { x: 206, y: 14, height: 22 },
  { x: 216, y: 19, height: 12 },
];

/** The hero picture. The interviewers take their seats when the page opens, then speak in turn. */
export function InterviewPanelArt({ className }: { className?: string }) {
  return (
    <svg role="img" aria-label="Three AI interviewers sitting at a table" viewBox="0 0 400 230" className={className}>
      {/* The bubble moves to whoever is speaking. */}
      <g className="motion-safe:animate-turn-bubble">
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
              style={{ animationDelay: `${index * -0.3}s` }}
            />
          ))}
        </g>
      </g>
      {SEATS.map(({ id, center, circle, turnDelay }, index) => (
        <g key={id}>
          <circle className={circle} cx={center} cy={122} r={54} />
          {/* This svg clips at the table, so each person comes up from behind it. */}
          <svg x={center - 54} y={62} width={108} height={118} viewBox="0 0 120 124">
            {/* CSS and not GSAP: it starts with the first paint, before any JavaScript has loaded. */}
            <g className="motion-safe:animate-take-seat" style={{ animationDelay: `${index * 140}ms` }}>
              <Interviewer id={id} turnDelay={turnDelay} />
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
