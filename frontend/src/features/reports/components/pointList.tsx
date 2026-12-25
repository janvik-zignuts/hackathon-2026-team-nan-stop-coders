import type { ReactNode } from 'react';

type PointListProps = {
  title: string;
  items: { key: string; content: ReactNode }[];
  /** Decoration before each line. Leave it out for numbers. */
  icon?: ReactNode;
};

/** A titled list of short lines. Shows nothing when there are none. */
export function PointList({ title, items, icon }: PointListProps) {
  if (!items.length) return null;
  const List = icon ? 'ul' : 'ol';
  return (
    <section className="flex min-w-0 flex-col gap-4">
      <h2>{title}</h2>
      <List className="flex flex-col gap-3">
        {items.map(({ key, content }, index) => (
          <li key={key} className="grid grid-cols-[1.5rem_minmax(0,1fr)] gap-3">
            <span aria-hidden className="font-bold text-primary tabular-nums [&_svg]:size-6">
              {icon ?? `${index + 1}.`}
            </span>
            <div className="min-w-0 wrap-break-word">{content}</div>
          </li>
        ))}
      </List>
    </section>
  );
}
