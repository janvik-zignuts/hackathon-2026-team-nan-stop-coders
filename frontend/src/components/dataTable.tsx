import { Fragment, type ReactNode } from 'react';

import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { Table, TableBody, TableCaption, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { DEFAULT_ROWS } from '@/lib/pagination';
import { cn } from '@/lib/utils';

export type DataTableColumn<Row> = {
  /** Unique within the table. */
  id: string;
  header: string;
  cell: (row: Row) => ReactNode;
  /** The column that names the row. Set it on one column. */
  isRowHeader?: boolean;
  align?: 'start' | 'center' | 'end';
  /** A width class for the column, such as `w-[20%]`, so that it does not depend on what is in the rows. */
  width?: string;
  /** The column of row actions. In the card layout it sits beside the row's name. */
  isActions?: boolean;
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
  /** Shows the shimmer rows again while the next ones load, in place of the current rows. */
  isRefreshing?: boolean;
  error?: { message: string } | null;
  onRetry?: () => void;
  /** Shown instead of the table when there are no rows. */
  emptyState: ReactNode;
  skeletonRows?: number;
  /** Shows each row as a labelled card where the table would have to scroll sideways. */
  stackWhenNarrow?: boolean;
};

const ALIGN_CLASSES = { start: undefined, center: 'text-center', end: 'text-right' };
const alignClass = (align: DataTableColumn<unknown>['align']) => ALIGN_CLASSES[align ?? 'start'];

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
  skeletonRows = DEFAULT_ROWS,
  stackWhenNarrow = false,
}: DataTableProps<Row>) {
  const showSkeleton = isPending || isRefreshing;

  if (!showSkeleton && error) {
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

  // The last answer can be an empty one, so the wait for the next shows here too.
  if (!showSkeleton && !data?.length) {
    return <div className="relative overflow-hidden rounded-xl">{emptyState}</div>;
  }

  // Rows already on screen set the number, so a reload keeps the table's height.
  const rowCount = data?.length || skeletonRows;

  const skeletonOf = ({ align, skeleton }: DataTableColumn<Row>) => (
    <div className={cn('flex flex-col gap-2', align === 'end' && 'items-end', align === 'center' && 'items-center')}>
      {skeleton ?? <Skeleton className="h-4 w-24" />}
    </div>
  );

  const titleColumn = columns.find(({ isRowHeader }) => isRowHeader);
  const actionsColumn = columns.find(({ isActions }) => isActions);
  const detailColumns = columns.filter((column) => column !== titleColumn && column !== actionsColumn);

  // One card: the row's name and actions on top, then every other column with its header as the label.
  const renderCard = (key: string | number, content: (column: DataTableColumn<Row>) => ReactNode) => (
    <li key={key} className="space-y-3 rounded-xl border bg-card p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-32 flex-1 font-bold wrap-break-word">{titleColumn && content(titleColumn)}</div>
        {actionsColumn && <div className="ml-auto shrink-0">{content(actionsColumn)}</div>}
      </div>
      <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-2 text-sm">
        {detailColumns.map((column) => (
          <Fragment key={column.id}>
            <dt className="text-muted-foreground">{column.header}</dt>
            <dd className="wrap-break-word">{content(column)}</dd>
          </Fragment>
        ))}
      </dl>
    </li>
  );

  const table = (
    <div
      aria-hidden={showSkeleton || undefined}
      className={cn('relative overflow-hidden rounded-xl border bg-card', stackWhenNarrow && 'hidden @4xl:block')}
    >
      <Table className="[&_td]:px-5 [&_td]:py-3 [&_th]:px-5">
        <TableCaption className="sr-only">{caption}</TableCaption>
        <TableHeader className="bg-muted">
          <TableRow>
            {columns.map(({ id, header, align, width }) => (
              <TableHead key={id} className={cn('h-12', alignClass(align), width)}>
                {header}
              </TableHead>
            ))}
          </TableRow>
        </TableHeader>
        <TableBody>
          {showSkeleton
            ? Array.from({ length: rowCount }, (_, index) => (
                <TableRow key={index} className="h-17">
                  {columns.map((column) => (
                    <TableCell key={column.id}>{skeletonOf(column)}</TableCell>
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
  );

  return (
    <>
      {showSkeleton && (
        <p role="status" className="sr-only">
          {isPending ? 'Loading' : 'Updating'} {caption.toLowerCase()}…
        </p>
      )}
      {stackWhenNarrow ? (
        <div className="@container">
          {table}
          <div aria-hidden={showSkeleton || undefined} className="@4xl:hidden">
            <ul aria-label={caption} className="flex flex-col gap-3">
              {showSkeleton
                ? Array.from({ length: rowCount }, (_, index) => renderCard(index, skeletonOf))
                : data?.map((row) => renderCard(getRowId(row), ({ cell }) => cell(row)))}
            </ul>
          </div>
        </div>
      ) : (
        table
      )}
    </>
  );
}
