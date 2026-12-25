import Link from 'next/link';
import type { ComponentProps } from 'react';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { RowActions } from '@/components/rowActions';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatRecent } from '@/lib/formatDate';

import type { InterviewState, RecentInterview } from '../types';

const stateDisplay: Record<InterviewState, { label: string; variant: ComponentProps<typeof Badge>['variant'] }> = {
  open: { label: 'In progress', variant: 'secondary' },
  dropped: { label: 'Paused', variant: 'warning' },
  needs_team: { label: 'Needs your team', variant: 'warning' },
  submitted: { label: 'Finished', variant: 'success' },
};

const COLUMNS: DataTableColumn<RecentInterview>[] = [
  {
    id: 'candidate',
    header: 'Candidate',
    isRowHeader: true,
    cell: ({ candidate_name, job_title, campaign_name }) => (
      <>
        {candidate_name}
        <span className="block font-normal text-muted-foreground">
          {job_title}, {campaign_name}
        </span>
      </>
    ),
  },
  { id: 'started', header: 'Started', cell: ({ started_at }) => formatRecent(started_at) },
  {
    id: 'finished',
    header: 'Finished',
    cell: ({ submitted_at }) => (submitted_at ? formatRecent(submitted_at) : 'Not yet'),
  },
  {
    id: 'state',
    header: 'State',
    cell: ({ state }) => <Badge variant={stateDisplay[state].variant}>{stateDisplay[state].label}</Badge>,
  },
  {
    id: 'actions',
    header: 'Actions',
    align: 'end',
    cell: ({ application_id, campaign_id, candidate_name }) => (
      <RowActions>
        <Button
          variant="outline"
          size="sm"
          nativeButton={false}
          render={<Link href={`/campaigns/${campaign_id}/candidates/${application_id}`} />}
        >
          Open profile<span className="sr-only"> of {candidate_name}</span>
        </Button>
      </RowActions>
    ),
  },
];

type RecentInterviewsTableProps = { interviews: RecentInterview[]; isFiltered: boolean };

export const RecentInterviewsTable = ({ interviews, isFiltered }: RecentInterviewsTableProps) => (
  <DataTable
    caption="Recent interviews"
    columns={COLUMNS}
    data={interviews}
    // One person can have two interviews, after a second try.
    getRowId={({ application_id, started_at }) => `${application_id} ${started_at}`}
    emptyState={
      isFiltered ? (
        <EmptyState title="No interviews match" description="Try another opening or other days." />
      ) : (
        <EmptyState title="No interviews yet" description="They show up here when a candidate starts one." />
      )
    }
  />
);
