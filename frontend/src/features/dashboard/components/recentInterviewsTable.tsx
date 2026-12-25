import Link from 'next/link';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { RowActions } from '@/components/rowActions';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { candidateStatusDisplay } from '@/lib/candidateStatus';
import { formatRecent } from '@/lib/formatDate';

import type { RecentInterview } from '../types';

const COLUMNS: DataTableColumn<RecentInterview>[] = [
  {
    id: 'candidate',
    header: 'Candidate',
    isRowHeader: true,
    cell: ({ name, jobTitle }) => (
      <>
        {name}
        <span className="block font-normal text-muted-foreground">{jobTitle}</span>
      </>
    ),
  },
  { id: 'finished', header: 'Finished', cell: ({ finishedAt }) => formatRecent(finishedAt) },
  {
    id: 'score',
    header: 'Score',
    align: 'end',
    cell: ({ score }) => <span className="tabular-nums">{score} of 100</span>,
  },
  {
    id: 'status',
    header: 'Status',
    cell: ({ status }) => {
      const { label, variant } = candidateStatusDisplay[status];
      return <Badge variant={variant}>{label}</Badge>;
    },
  },
  {
    id: 'actions',
    header: 'Actions',
    align: 'end',
    cell: ({ candidateId, name }) => (
      <RowActions>
        <Button variant="outline" size="sm" nativeButton={false} render={<Link href={`/reports/${candidateId}`} />}>
          Open report<span className="sr-only"> of {name}</span>
        </Button>
      </RowActions>
    ),
  },
];

export const RecentInterviewsTable = ({ interviews }: { interviews: RecentInterview[] }) => (
  <DataTable
    caption="Recent interviews"
    columns={COLUMNS}
    data={interviews}
    getRowId={({ candidateId }) => candidateId}
    emptyState={<EmptyState title="No interviews yet" />}
  />
);
