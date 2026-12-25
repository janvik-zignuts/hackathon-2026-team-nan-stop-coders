import { SearchIcon, SearchXIcon, UsersIcon } from 'lucide-react';
import Link from 'next/link';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { FilterPills } from '@/components/filterPills';
import { RowActions, RowActionsSkeleton } from '@/components/rowActions';
import type { SelectOption } from '@/components/selectBox';
import { TextInput } from '@/components/textInput';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';

import { candidateStageDisplay, SOURCE_LABELS } from '../display';
import { CANDIDATE_STAGE_FILTERS, type CandidateFilters } from '../searchParams';
import type { CandidateListItem } from '../types';
import { CandidateFilterBar } from './candidateFilterBar';

const STAGE_LABELS: Record<(typeof CANDIDATE_STAGE_FILTERS)[number], string> = {
  all: 'All',
  interview: 'Interview',
  selected: 'Shortlisted',
  rejected: 'Rejected',
};

const STAGE_OPTIONS = CANDIDATE_STAGE_FILTERS.map((stage) => ({ value: stage, label: STAGE_LABELS[stage] }));

function getColumns(): DataTableColumn<CandidateListItem>[] {
  return [
    {
      id: 'candidate',
      header: 'Candidate',
      isRowHeader: true,
      cell: ({ name, job }) => (
        <>
          {name}
          <span className="block font-normal text-muted-foreground">{job?.name ?? 'No job'}</span>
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
      id: 'campaign',
      header: 'Campaign',
      cell: ({ campaign }) => campaign?.name ?? 'Added directly',
      skeleton: <Skeleton className="h-4 w-28" />,
    },
    {
      id: 'match',
      header: 'Match with role',
      align: 'end',
      cell: ({ match_score }) => <span className="tabular-nums">{match_score === null ? '—' : `${match_score}%`}</span>,
      skeleton: <Skeleton className="ml-auto h-4 w-10" />,
    },
    {
      id: 'source',
      header: 'Source',
      cell: ({ source }) => SOURCE_LABELS[source],
      skeleton: <Skeleton className="h-4 w-20" />,
    },
    {
      id: 'status',
      header: 'Status',
      cell: (candidate) => {
        const { label, variant } = candidateStageDisplay(candidate);
        return <Badge variant={variant}>{label}</Badge>;
      },
      skeleton: <Skeleton className="h-6 w-24 rounded-full" />,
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
            Open profile
            <span className="sr-only"> of {name}</span>
          </Button>
        </RowActions>
      ),
      skeleton: <RowActionsSkeleton />,
    },
  ];
}

export type CandidateListViewProps = {
  candidates: CandidateListItem[] | undefined;
  total: number | undefined;
  isPending: boolean;
  isRefreshing?: boolean;
  error?: { message: string } | null;
  onRetry?: () => void;
  filters: CandidateFilters;
  positions: readonly SelectOption[];
  onFiltersChange: (patch: Partial<CandidateFilters>) => void;
  onReset: () => void;
};

export function CandidateListView({
  candidates,
  total,
  filters,
  positions,
  onFiltersChange,
  onReset,
  ...tableProps
}: CandidateListViewProps) {
  const isFiltered = !!filters.q || filters.stage !== 'all' || !!filters.job_id || filters.type !== 'all';

  return (
    <section aria-label="Candidates" className="flex flex-col gap-4">
      <TextInput
        type="search"
        label="Search by name or email"
        placeholder="Search candidates"
        startIcon={<SearchIcon />}
        maxLength={200}
        value={filters.q}
        debounceMs={300}
        onValueChange={(q) => onFiltersChange({ q })}
        containerClassName="min-w-0 max-w-105"
      />
      <FilterPills
        label="Filter by status"
        options={STAGE_OPTIONS}
        value={filters.stage}
        onValueChange={(stage) => onFiltersChange({ stage })}
      />
      <CandidateFilterBar positions={positions} filters={filters} onFiltersChange={onFiltersChange} />
      <p role="status" className="sr-only">
        {total !== undefined && `${total} ${total === 1 ? 'candidate' : 'candidates'}.`}
      </p>
      <DataTable
        {...tableProps}
        caption="Candidates"
        columns={getColumns()}
        data={candidates}
        getRowId={(candidate) => candidate.application_id}
        emptyState={
          isFiltered ? (
            <EmptyState
              icon={<SearchXIcon />}
              title="No candidates match"
              description="Try another search, status or position."
              actions={
                <Button type="button" variant="outline" onClick={onReset}>
                  Show everyone
                </Button>
              }
            />
          ) : (
            <EmptyState icon={<UsersIcon />} title="No candidates yet" description="Add one to get started." />
          )
        }
      />
    </section>
  );
}
