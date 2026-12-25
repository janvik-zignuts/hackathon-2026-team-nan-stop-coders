/** Three rising bars with 1 to 3 of them filled. Always put the level's name next to it. */
export function LevelBars({ level }: { level: 1 | 2 | 3 }) {
  return (
    <svg aria-hidden width="20" height="18" viewBox="0 0 20 18" className="shrink-0">
      {[1, 2, 3].map((bar) => (
        <rect
          key={bar}
          x={(bar - 1) * 7}
          y={18 - bar * 6}
          width="5"
          height={bar * 6}
          rx="2"
          className={bar <= level ? 'fill-primary' : 'fill-border'}
        />
      ))}
    </svg>
  );
}
