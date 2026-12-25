import Link from 'next/link';
import { useId } from 'react';

import { DataTable, NameCell, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { FilterPills } from '@/components/filterPills';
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
      key: 'candidate',
      header: 'Candidate',
      width: '28%',
      cell: ({ name, job }) => <NameCell name={name} detail={job} />,
    },
    {
      key: 'match',
      header: 'Match with role',
      width: '16%',
      align: 'right',
      cell: ({ matchPercent }) => `${matchPercent}%`,
    },
    {
      key: 'score',
      header: 'Score',
      width: '16%',
      align: 'right',
      cell: ({ score }) => (score === null ? 'Not scored yet' : `${score} of 100`),
    },
    { key: 'status', header: 'Status', width: '20%', cell: ({ status }) => <CandidateStatusBadge status={status} /> },
    {
      key: 'actions',
      header: 'Actions',
      hideHeader: true,
      width: '20%',
      cell: (candidate) => {
        const hasReport = canOpenReports && candidate.score !== null;
        return (
          <Button
            variant="ghost"
            className="px-3 max-panel:-ml-3"
            nativeButton={false}
            render={<Link href={`${hasReport ? '/reports' : '/candidates'}/${candidate.id}`} />}
          >
            {hasReport ? 'Open report' : 'Open profile'}
            <span className="sr-only"> of {candidate.name}</span>
          </Button>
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
      {list.items.length ? (
        <DataTable
          label="Candidates"
          columns={columns}
          rows={list.items}
          getKey={(candidate) => candidate.id}
          isRefreshing={isRefreshing}
        />
      ) : (
        <EmptyState
          title="No candidates match"
          actions={
            <Button type="button" variant="outline" onClick={onReset}>
              Show everyone
            </Button>
          }
        />
      )}
    </section>
  );
}
