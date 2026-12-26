import { FileTextIcon, SearchXIcon } from 'lucide-react';
import Link from 'next/link';
import type { ReactNode } from 'react';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { ProgressBar } from '@/components/progressBar';
import { RowActions, RowActionsSkeleton } from '@/components/rowActions';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { formatDay } from '@/lib/formatDate';

import { getReportBadge } from '../display';
import type { Report, ReportPerson } from '../types';

export type ReportRow = {
  person: ReportPerson;
  /** undefined while it loads, or when that failed. */
  report: Report | undefined;
  hasFailed: boolean;
};

/** A cell that needs the report itself, which loads after the names. */
const fromReport = (skeleton: ReactNode, failed: ReactNode, show: (report: Report) => ReactNode) => ({
  skeleton,
  cell: ({ report, hasFailed }: ReportRow) => (report ? show(report) : hasFailed ? failed : skeleton),
});

const columns: DataTableColumn<ReportRow>[] = [
  {
    id: 'name',
    header: 'Name',
    isRowHeader: true,
    cell: ({ person }) => (
      <>
        {person.name}
        <span className="block font-normal text-muted-foreground">{person.job.name}</span>
      </>
    ),
    skeleton: (
      <>
        <Skeleton className="h-4 w-40" />
        <Skeleton className="h-3 w-28" />
      </>
    ),
  },
  {
    id: 'finished',
    header: 'Finished',
    ...fromReport(<Skeleton className="h-4 w-24" />, '—', (report) => (
      <span className="tabular-nums">{getFinishedText(report)}</span>
    )),
  },
  {
    id: 'score',
    header: 'Score of 100',
    ...fromReport(<Skeleton className="h-4 w-28" />, '—', (report) => <Score report={report} />),
  },
  {
    id: 'status',
    header: 'Status',
    ...fromReport(<Skeleton className="h-6 w-28 rounded-full" />, 'Could not be loaded', (report) => {
      const { label, variant } = getReportBadge(report);
      return <Badge variant={variant}>{label}</Badge>;
    }),
  },
  {
    id: 'actions',
    header: 'Actions',
    align: 'end',
    isActions: true,
    cell: ({ person: { application_id, name, is_closed }, report }) => {
      const isReady = report?.state === 'ready';
      return (
        <RowActions>
          <Button
            variant={isReady && !is_closed ? 'default' : 'outline'}
            size="sm"
            nativeButton={false}
            render={<Link href={`/reports/${encodeURIComponent(application_id)}`} />}
          >
            {isReady ? 'Read report' : 'Open'}
            <span className="sr-only">{isReady ? ` of ${name}` : ` the report of ${name}`}</span>
          </Button>
        </RowActions>
      );
    },
    skeleton: <RowActionsSkeleton />,
  },
];

/** The day, or how far they are while rounds are still open. */
function getFinishedText({ state, finished_at, rounds }: Report): string {
  if (state === 'in_progress' || state === 'needs_team') {
    const counted = rounds.filter(({ left_out }) => !left_out);
    return `${counted.filter(({ finished }) => finished).length} of ${counted.length} rounds`;
  }
  return finished_at ? formatDay(finished_at) : 'Not yet';
}

function Score({ report: { state, score, marks_hidden, name } }: { report: Report }) {
  if (marks_hidden) return <span className="text-muted-foreground">Rate first</span>;
  if (!score || score.total === null) {
    return <span className="text-muted-foreground">{state === 'ready' ? 'Not complete' : 'No score yet'}</span>;
  }
  return (
    <div className="flex items-center gap-3">
      <strong className="tabular-nums">{score.total}</strong>
      <ProgressBar value={score.total} label={`Score of ${name}`} className="w-28" />
    </div>
  );
}

type ReportTableProps = {
  rows: ReportRow[] | undefined;
  isPending: boolean;
  error: { message: string } | null;
  onRetry: () => void;
  isFiltered: boolean;
  onClear: () => void;
};

export function ReportTable({ rows, isFiltered, onClear, ...tableProps }: ReportTableProps) {
  return (
    <DataTable
      {...tableProps}
      caption="Reports"
      columns={columns}
      data={rows}
      getRowId={({ person }) => person.application_id}
      stackWhenNarrow
      emptyState={
        isFiltered ? (
          <EmptyState
            icon={<SearchXIcon />}
            title="No reports match"
            description="Try another word, or show every report again."
            actions={
              <Button type="button" variant="outline" onClick={onClear}>
                Show all reports
              </Button>
            }
          />
        ) : (
          <EmptyState
            icon={<FileTextIcon />}
            title="No reports yet"
            description="Candidates appear here once they are in a round."
          />
        )
      }
    />
  );
}
