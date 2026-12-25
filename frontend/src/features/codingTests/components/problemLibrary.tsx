import { SearchIcon, SearchXIcon } from 'lucide-react';
import Link from 'next/link';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { FilterPills } from '@/components/filterPills';
import { RowActions } from '@/components/rowActions';
import { TextInput } from '@/components/textInput';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';

import { levelDisplay } from '../problemLevels';
import type { ProblemFilters } from '../searchParams';
import { PROBLEM_LEVELS, type ProblemSummary } from '../types';
import { ProblemLevelLabel } from './problemLevelLabel';

const levelOptions = [
  { value: 'all' as const, label: 'All levels' },
  ...PROBLEM_LEVELS.map((level) => ({ value: level, label: levelDisplay[level].label })),
];

type ProblemLibraryProps = {
  problems: ProblemSummary[];
  filters: ProblemFilters;
  onFiltersChange: (patch: Partial<ProblemFilters>) => void;
  onReset: () => void;
  chosenIds: readonly string[];
  onToggle: (id: string) => void;
};

export function ProblemLibrary({
  problems,
  filters,
  onFiltersChange,
  onReset,
  chosenIds,
  onToggle,
}: ProblemLibraryProps) {
  const search = filters.q.trim().toLowerCase();
  const visible = problems.filter(
    ({ name, topic, level }) =>
      (filters.level === 'all' || level === filters.level) && `${name} ${topic}`.toLowerCase().includes(search),
  );

  const columns: DataTableColumn<ProblemSummary>[] = [
    {
      id: 'problem',
      header: 'Problem',
      isRowHeader: true,
      cell: ({ id, name, topic }) => (
        <label className="flex min-h-11 cursor-pointer items-center gap-3.5">
          <input
            type="checkbox"
            className="size-6 shrink-0 accent-primary"
            checked={chosenIds.includes(id)}
            onChange={() => onToggle(id)}
          />
          <span>
            {name}
            <span className="block font-normal text-muted-foreground">{topic}</span>
          </span>
        </label>
      ),
    },
    { id: 'level', header: 'Level', cell: ({ level }) => <ProblemLevelLabel level={level} /> },
    {
      id: 'time',
      header: 'Time',
      cell: ({ minutes }) => <span className="tabular-nums">{minutes} min</span>,
    },
    {
      id: 'checks',
      header: 'Checks',
      align: 'end',
      cell: ({ checkCount }) => <span className="tabular-nums">{checkCount}</span>,
    },
    {
      id: 'actions',
      header: 'Actions',
      align: 'end',
      cell: ({ id, name }) => (
        <RowActions>
          <Button
            variant="outline"
            size="sm"
            nativeButton={false}
            render={<Link href={`/templates/coding/problems/${encodeURIComponent(id)}`} />}
          >
            Open<span className="sr-only"> {name}</span>
          </Button>
        </RowActions>
      ),
    },
  ];

  return (
    <section aria-label="Problem library" className="flex min-w-0 flex-col gap-5">
      <TextInput
        type="search"
        label="Search by name or topic"
        placeholder="Search problems"
        startIcon={<SearchIcon />}
        value={filters.q}
        onValueChange={(q) => onFiltersChange({ q })}
        containerClassName="min-w-0 max-w-105"
      />
      <FilterPills
        label="Level"
        options={levelOptions}
        value={filters.level}
        onValueChange={(level) => onFiltersChange({ level })}
      />
      <p role="status" className="text-muted-foreground">
        Showing {visible.length} of {problems.length} problems
      </p>
      <DataTable
        caption="Coding problems"
        columns={columns}
        data={visible}
        getRowId={({ id }) => id}
        emptyState={
          <EmptyState
            icon={<SearchXIcon />}
            title="No problems match"
            actions={
              <Button type="button" variant="outline" onClick={onReset}>
                Show everything
              </Button>
            }
          />
        }
      />
    </section>
  );
}

const SKELETON_COLUMNS: DataTableColumn<ProblemSummary>[] = [
  {
    id: 'problem',
    header: 'Problem',
    isRowHeader: true,
    cell: () => null,
    skeleton: (
      <div className="flex min-h-11 items-center gap-3.5">
        <Skeleton className="size-6 shrink-0 rounded" />
        <div className="flex flex-col gap-2">
          <Skeleton className="h-4 w-40" />
          <Skeleton className="h-3 w-24" />
        </div>
      </div>
    ),
  },
  { id: 'level', header: 'Level', cell: () => null, skeleton: <Skeleton className="h-6 w-20 rounded-full" /> },
  { id: 'time', header: 'Time', cell: () => null, skeleton: <Skeleton className="h-4 w-12" /> },
  { id: 'checks', header: 'Checks', align: 'end', cell: () => null, skeleton: <Skeleton className="h-4 w-8" /> },
  {
    id: 'actions',
    header: 'Actions',
    align: 'end',
    cell: () => null,
    skeleton: <Skeleton className="h-9 w-16 rounded-full" />,
  },
];

/** The loading placeholder, shaped like the real search bar, filters and table. */
export function ProblemLibrarySkeleton() {
  return (
    <section aria-label="Problem library" className="flex min-w-0 flex-col gap-5">
      <Skeleton className="h-12 w-full max-w-105 rounded-xl" />
      <div className="flex flex-wrap gap-2">
        {Array.from({ length: 4 }, (_, index) => (
          <Skeleton key={index} className="h-9 w-24 rounded-full" />
        ))}
      </div>
      <DataTable
        caption="Coding problems"
        columns={SKELETON_COLUMNS}
        data={undefined}
        getRowId={({ id }) => id}
        emptyState={null}
        isPending
      />
    </section>
  );
}
