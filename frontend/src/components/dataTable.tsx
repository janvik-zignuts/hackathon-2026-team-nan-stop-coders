import type { ReactNode } from 'react';

import { LinearProgress } from '@/components/linearProgress';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { Table, TableBody, TableCaption, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { cn } from '@/lib/utils';

export type DataTableColumn<Row> = {
  /** Unique within the table. */
  id: string;
  header: string;
  cell: (row: Row) => ReactNode;
  /** The column that names the row. Set it on one column. */
  isRowHeader?: boolean;
  align?: 'start' | 'end';
  /** The loading placeholder. Give it the shape of the cell, so nothing moves when the data arrives. */
  skeleton?: ReactNode;
};

type DataTableProps<Row> = {
  /** Names the table for screen readers, such as "Users". */
  caption: string;
  columns: readonly DataTableColumn<Row>[];
  data: readonly Row[] | undefined;
  getRowId: (row: Row) => string;
  /** Shows the shimmer rows. */
  isPending?: boolean;
  /** Shows a progress bar and dims the current rows while the next ones load. */
  isRefreshing?: boolean;
  error?: { message: string } | null;
  onRetry?: () => void;
  /** Shown instead of the table when there are no rows. */
  emptyState: ReactNode;
  skeletonRows?: number;
};

const alignClass = (align: DataTableColumn<unknown>['align']) => (align === 'end' ? 'text-right' : undefined);

/** The one data table of the app, with its loading, error and empty states. Paging sits beside it, not inside. */
export function DataTable<Row>({
  caption,
  columns,
  data,
  getRowId,
  isPending = false,
  isRefreshing = false,
  error,
  onRetry,
  emptyState,
  skeletonRows = 6,
}: DataTableProps<Row>) {
  if (!isPending && error) {
    return (
      <div role="alert" className="flex flex-col items-start gap-2">
        <p>{error.message}</p>
        {onRetry && (
          <Button type="button" variant="outline" onClick={onRetry}>
            Try again
          </Button>
        )}
      </div>
    );
  }

  const progress = isRefreshing && <LinearProgress label={`Updating ${caption.toLowerCase()}…`} />;

  // The last answer can be an empty one, so the wait for the next shows here too.
  if (!isPending && !data?.length) {
    return (
      <div className="relative overflow-hidden rounded-xl">
        {progress}
        {emptyState}
      </div>
    );
  }

  return (
    <>
      {isPending && (
        <p role="status" className="sr-only">
          Loading {caption.toLowerCase()}…
        </p>
      )}
      <div aria-hidden={isPending || undefined} className="relative overflow-hidden rounded-xl border bg-card">
        {progress}
        <Table
          aria-busy={isRefreshing}
          className="transition-opacity aria-busy:opacity-60 [&_td]:px-5 [&_td]:py-3 [&_th]:px-5"
        >
          <TableCaption className="sr-only">{caption}</TableCaption>
          <TableHeader className="bg-muted">
            <TableRow>
              {columns.map(({ id, header, align }) => (
                <TableHead key={id} className={cn('h-12', alignClass(align))}>
                  {header}
                </TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {isPending
              ? Array.from({ length: skeletonRows }, (_, index) => (
                  <TableRow key={index} className="h-17">
                    {columns.map(({ id, align, skeleton }) => (
                      <TableCell key={id}>
                        <div className={cn('flex flex-col gap-2', align === 'end' && 'items-end')}>
                          {skeleton ?? <Skeleton className="h-4 w-24" />}
                        </div>
                      </TableCell>
                    ))}
                  </TableRow>
                ))
              : data?.map((row) => (
                  <TableRow key={getRowId(row)}>
                    {columns.map(({ id, cell, align, isRowHeader }) =>
                      isRowHeader ? (
                        <TableHead key={id} scope="row" className={cn('py-3 whitespace-normal', alignClass(align))}>
                          {cell(row)}
                        </TableHead>
                      ) : (
                        <TableCell key={id} className={alignClass(align)}>
                          {cell(row)}
                        </TableCell>
                      ),
                    )}
                  </TableRow>
                ))}
          </TableBody>
        </Table>
      </div>
    </>
  );
}
