import { SearchXIcon } from 'lucide-react';
import Link from 'next/link';
import { useId } from 'react';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { FilterPills } from '@/components/filterPills';
import { RowActions } from '@/components/rowActions';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { CANDIDATE_STATUSES, candidateStatusDisplay } from '@/lib/candidateStatus';

import type { CandidateFilters } from '../searchParams';
import type { Candidate, CandidateList } from '../types';
import { CandidateStatusBadge } from './candidateStatusBadge';

const STATUS_OPTIONS = [
  { value: 'all', label: 'All' },
  ...CANDIDATE_STATUSES.map((status) => ({ value: status, label: candidateStatusDisplay[status].label })),
] as const;

type CandidateListViewProps = {
  list: CandidateList;
  isRefreshing: boolean;
  filters: CandidateFilters;
  onFiltersChange: (patch: Partial<CandidateFilters>) => void;
  onReset: () => void;
  canOpenReports: boolean;
};

export function CandidateListView({
  list,
  isRefreshing,
  filters,
  onFiltersChange,
  onReset,
  canOpenReports,
}: CandidateListViewProps) {
  const id = useId();
  const columns: DataTableColumn<Candidate>[] = [
    {
      id: 'candidate',
      header: 'Candidate',
      isRowHeader: true,
      cell: ({ name, job }) => (
        <>
          {name}
          <span className="block font-normal text-muted-foreground">{job}</span>
        </>
      ),
    },
    {
      id: 'match',
      header: 'Match with role',
      align: 'end',
      cell: ({ matchPercent }) => <span className="tabular-nums">{matchPercent}%</span>,
    },
    {
      id: 'score',
      header: 'Score',
      align: 'end',
      cell: ({ score }) => (
        <span className="tabular-nums">{score === null ? 'Not scored yet' : `${score} of 100`}</span>
      ),
    },
    { id: 'status', header: 'Status', cell: ({ status }) => <CandidateStatusBadge status={status} /> },
    {
      id: 'actions',
      header: 'Actions',
      align: 'end',
      cell: (candidate) => {
        const hasReport = canOpenReports && candidate.score !== null;
        return (
          <RowActions>
            <Button
              variant="outline"
              size="sm"
              nativeButton={false}
              render={<Link href={`${hasReport ? '/reports' : '/candidates'}/${candidate.id}`} />}
            >
              {hasReport ? 'Open report' : 'Open profile'}
              <span className="sr-only"> of {candidate.name}</span>
            </Button>
          </RowActions>
        );
      },
    },
  ];

  return (
    <section aria-label="Candidates" className="flex flex-col gap-4">
      <div className="flex max-w-105 flex-col gap-1.5">
        <Label htmlFor={id}>Search by name or position</Label>
        <Input
          id={id}
          type="search"
          autoComplete="off"
          value={filters.q}
          onChange={(event) => onFiltersChange({ q: event.target.value })}
        />
      </div>
      <FilterPills
        label="Filter by status"
        options={STATUS_OPTIONS}
        value={filters.status}
        onValueChange={(status) => onFiltersChange({ status })}
      />
      <p role="status" className="text-muted-foreground">
        Showing {list.items.length} of the {list.recentCount} most recent
      </p>
      <DataTable
        caption="Candidates"
        columns={columns}
        data={list.items}
        getRowId={(candidate) => candidate.id}
        isRefreshing={isRefreshing}
        emptyState={
          <EmptyState
            icon={<SearchXIcon />}
            title="No candidates match"
            actions={
              <Button type="button" variant="outline" onClick={onReset}>
                Show everyone
              </Button>
            }
          />
        }
      />
    </section>
  );
}
