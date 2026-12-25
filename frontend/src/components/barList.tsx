import type { ReactNode } from 'react';

import { cn } from '@/lib/utils';

import { ProgressBar } from './progressBar';

export type BarListItem = {
  key: string;
  label: ReactNode;
  /** 0 to 100. */
  percent: number;
  value: ReactNode;
  /** The whole row in words, for screen readers. */
  barLabel: string;
};

type BarListProps = {
  items: readonly BarListItem[];
  /** Set the columns here when the labels are longer or shorter: `[&>li]:panel:grid-cols-[…]`. */
  className?: string;
};

/** Rows of label, bar and value. */
export function BarList({ items, className }: BarListProps) {
  return (
    <ul className={cn('flex flex-col gap-4', className)}>
      {items.map(({ key, label, percent, value, barLabel }) => (
        <li
          key={key}
          className="grid grid-cols-[6.5rem_minmax(0,1fr)_minmax(3.25rem,auto)] items-center gap-3 panel:grid-cols-[8.75rem_minmax(0,1fr)_4rem] panel:gap-4"
        >
          <span>{label}</span>
          <ProgressBar value={percent} label={barLabel} />
          <span className="text-right font-bold tabular-nums">{value}</span>
        </li>
      ))}
    </ul>
  );
}
