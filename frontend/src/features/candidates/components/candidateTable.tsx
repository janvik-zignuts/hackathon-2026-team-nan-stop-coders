import Link from 'next/link';
import type { ReactNode } from 'react';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { RowActions } from '@/components/rowActions';
import { StageBadges } from '@/components/stageBadges';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { sourceLabels } from '@/lib/candidateStage';
import { formatDay } from '@/lib/formatDate';

import type { CandidateListItem } from '../types';

const COLUMNS: DataTableColumn<CandidateListItem>[] = [
  {
    id: 'candidate',
    header: 'Candidate',
    isRowHeader: true,
    cell: ({ name, job }) => (
      <>
        {name}
        <span className="block font-normal text-muted-foreground">{job.name}</span>
      </>
    ),
  },
  { id: 'campaign', header: 'Campaign', cell: ({ campaign }) => campaign?.name ?? 'Added directly' },
  { id: 'source', header: 'Source', cell: ({ source }) => sourceLabels[source] },
  {
    id: 'match',
    header: 'Resume match',
    align: 'end',
    cell: ({ match_score }) => (
      <span className="tabular-nums">{match_score === null ? 'Not matched yet' : `${match_score}%`}</span>
    ),
  },
  { id: 'added', header: 'Added', cell: ({ created_at }) => formatDay(created_at) },
  {
    id: 'stage',
    header: 'Stage',
    cell: ({ stage, on_hold, is_closed }) =>
      is_closed && stage !== 'selected' && stage !== 'rejected' ? (
        <Badge variant="secondary">Withdrawn</Badge>
      ) : (
        <StageBadges stage={stage} onHold={on_hold} />
      ),
  },
  {
    id: 'actions',
    header: 'Actions',
    align: 'end',
    cell: ({ application_id, campaign, name }) => (
      <RowActions>
        <Button
          variant="outline"
          size="sm"
          nativeButton={false}
          render={
            <Link
              href={
                campaign ? `/campaigns/${campaign.id}/candidates/${application_id}` : `/candidates/${application_id}`
              }
            />
          }
        >
          Open profile<span className="sr-only"> of {name}</span>
        </Button>
      </RowActions>
    ),
  },
];

type CandidateTableProps = {
  items: readonly CandidateListItem[] | undefined;
  isPending: boolean;
  isRefreshing: boolean;
  error: { message: string } | null;
  onRetry: () => void;
  emptyState: ReactNode;
};

export const CandidateTable = ({ items, ...props }: CandidateTableProps) => (
  <DataTable caption="Candidates" columns={COLUMNS} data={items} getRowId={(item) => item.application_id} {...props} />
);
