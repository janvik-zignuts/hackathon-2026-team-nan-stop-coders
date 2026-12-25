/** Four short labels of what the AI looks for. They light up in turn, and stay still with reduced motion. */
export type LookingForLabels = readonly [string, string, string, string];

export function LookingFor({ labels }: { labels: LookingForLabels }) {
  return (
    <ul aria-label="AI looks for" className="flex flex-wrap gap-2 py-1">
      {labels.map((label, index) => (
        <li
          key={label}
          className="rounded-sm bg-background px-2.5 py-1 text-sm font-bold motion-safe:animate-looking-for"
          style={{ animationDelay: `${index * 1.5}s` }}
        >
          {label}
        </li>
      ))}
    </ul>
  );
}
