import type { ReactNode } from 'react';

import { cn } from '@/lib/utils';

type KeyValueListProps = { items: readonly { label: string; value: ReactNode }[]; className?: string };

/** Names on the left, values on the right. The names take the text colour inside a tinted Panel. */
export function KeyValueList({ items, className }: KeyValueListProps) {
  return (
    <dl className={cn('grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-2', className)}>
      {items.map(({ label, value }) => (
        <div key={label} className="contents">
          <dt className="text-muted-foreground group-data-tinted/panel:text-inherit">{label}</dt>
          <dd className="text-right font-bold break-words tabular-nums">{value}</dd>
        </div>
      ))}
    </dl>
  );
}
