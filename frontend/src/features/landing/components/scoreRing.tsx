/** A score out of 100. The ring fills and the number counts up when it scrolls into view. */
export function ScoreRing({ score, className }: { score: number; className?: string }) {
  return (
    <svg role="img" aria-label={`${score} of 100`} viewBox="0 0 168 168" className={className}>
      <circle cx={84} cy={84} r={70} fill="none" strokeWidth={16} className="stroke-border" />
      <circle
        cx={84}
        cy={84}
        r={70}
        pathLength={100}
        fill="none"
        strokeWidth={16}
        strokeLinecap="round"
        strokeDasharray={`${score} 100`}
        transform="rotate(-90 84 84)"
        data-motion="ring"
        className="stroke-primary"
      />
      <text
        x={84}
        y={90}
        textAnchor="middle"
        fontSize={42}
        data-motion="count"
        className="fill-foreground font-extrabold"
      >
        {score}
      </text>
      <text x={84} y={112} textAnchor="middle" fontSize={15} className="fill-muted-foreground">
        of 100
      </text>
    </svg>
  );
}
