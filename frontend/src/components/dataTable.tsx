import type { Key, ReactNode } from 'react';

import { cn } from '@/lib/utils';

export type DataTableColumn<T> = {
  key: string;
  header: string;
  cell: (row: T, index: number) => ReactNode;
  /** The header is only for screen readers, such as "Actions". */
  hideHeader?: boolean;
  align?: 'left' | 'right';
  /** Any CSS width, such as "28%". */
  width?: string;
};

type DataTableProps<T> = {
  /** Names the table for screen readers. */
  label: string;
  /** The first column names the row. */
  columns: readonly DataTableColumn<T>[];
  rows: readonly T[];
  getKey: (row: T, index: number) => Key;
  isRefreshing?: boolean;
  /** Smallest width before the table scrolls sideways. */
  minWidthClassName?: string;
};

/**
 * A table that turns each row into a card on small screens, with the header beside every value.
 * The roles are written out because `display: block` removes them in some browsers.
 */
export function DataTable<T>({
  label,
  columns,
  rows,
  getKey,
  isRefreshing = false,
  minWidthClassName = 'panel:min-w-[38.75rem]',
}: DataTableProps<T>) {
  return (
    <div role="region" aria-label={label} tabIndex={0} className="relative overflow-x-auto">
      <table
        role="table"
        aria-label={label}
        aria-busy={isRefreshing}
        className={cn('w-full border-separate border-spacing-0 text-left max-panel:block', minWidthClassName)}
      >
        <thead role="rowgroup" className="max-panel:sr-only">
          <tr role="row">
            {columns.map(({ key, header, hideHeader, align, width }) => (
              <th
                key={key}
                role="columnheader"
                scope="col"
                style={{ width }}
                className={cn(
                  'border-b px-3 py-2.5 text-sm font-bold text-muted-foreground',
                  align === 'right' && 'text-right',
                )}
              >
                {hideHeader ? <span className="sr-only">{header}</span> : header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody role="rowgroup" className="max-panel:flex max-panel:flex-col max-panel:gap-3">
          {rows.map((row, index) => (
            <tr
              key={getKey(row, index)}
              role="row"
              // Only a row that was not there before fades in, such as after a filter.
              className="animate-in duration-300 fade-in motion-reduce:animate-none max-panel:flex max-panel:flex-col max-panel:gap-2.5 max-panel:rounded-xl max-panel:border max-panel:px-5 max-panel:py-4.5 panel:hover:bg-muted/50"
            >
              {columns.map(({ key, header, cell, hideHeader, align }, columnIndex) => {
                const isRowHeader = columnIndex === 0;
                const Cell = isRowHeader ? 'th' : 'td';
                return (
                  <Cell
                    key={key}
                    role={isRowHeader ? 'rowheader' : 'cell'}
                    scope={isRowHeader ? 'row' : undefined}
                    className={cn(
                      'align-middle panel:border-b panel:px-3 panel:py-3.5',
                      isRowHeader && 'font-bold',
                      align === 'right' && 'tabular-nums panel:text-right panel:whitespace-nowrap',
                      !isRowHeader &&
                        !hideHeader &&
                        'max-panel:flex max-panel:items-center max-panel:justify-between max-panel:gap-4',
                    )}
                  >
                    {!isRowHeader && !hideHeader && (
                      <span aria-hidden className="text-muted-foreground panel:hidden">
                        {header}
                      </span>
                    )}
                    {cell(row, index)}
                  </Cell>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** A name with a quiet line under it, for the first column. */
export function NameCell({ name, detail }: { name: ReactNode; detail?: ReactNode }) {
  return (
    <span className="flex min-w-0 flex-col">
      <span className="break-words">{name}</span>
      {detail && <span className="text-sm font-normal break-words text-muted-foreground">{detail}</span>}
    </span>
  );
}
