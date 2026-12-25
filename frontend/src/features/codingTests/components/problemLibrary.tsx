import Link from 'next/link';
import { useId } from 'react';

import { DataTable, NameCell, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { FilterPills } from '@/components/filterPills';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';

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
  const searchId = useId();
  const search = filters.q.trim().toLowerCase();
  const visible = problems.filter(
    ({ name, topic, level }) =>
      (filters.level === 'all' || level === filters.level) && `${name} ${topic}`.toLowerCase().includes(search),
  );

  const columns: DataTableColumn<ProblemSummary>[] = [
    {
      key: 'problem',
      header: 'Problem',
      width: '40%',
      cell: ({ id, name, topic }) => (
        <label className="flex min-h-11 cursor-pointer items-center gap-3.5">
          <input
            type="checkbox"
            className="size-6 shrink-0 accent-primary"
            checked={chosenIds.includes(id)}
            onChange={() => onToggle(id)}
          />
          <NameCell name={name} detail={topic} />
        </label>
      ),
    },
    { key: 'level', header: 'Level', width: '17%', cell: ({ level }) => <ProblemLevelLabel level={level} /> },
    {
      key: 'time',
      header: 'Time',
      width: '13%',
      cell: ({ minutes }) => <span className="tabular-nums">{minutes} min</span>,
    },
    { key: 'checks', header: 'Checks', width: '12%', align: 'right', cell: ({ checkCount }) => checkCount },
    {
      key: 'actions',
      header: 'Actions',
      hideHeader: true,
      width: '18%',
      cell: ({ id, name }) => (
        <Button
          variant="ghost"
          className="px-3"
          nativeButton={false}
          render={<Link href={`/templates/coding/problems/${encodeURIComponent(id)}`} />}
        >
          Open<span className="sr-only"> {name}</span>
        </Button>
      ),
    },
  ];

  return (
    <section aria-label="Problem library" className="flex min-w-0 flex-col gap-5">
      <div className="flex max-w-105 flex-col gap-1.5">
        <Label htmlFor={searchId}>Search by name or topic</Label>
        <Input
          id={searchId}
          type="search"
          value={filters.q}
          onChange={(event) => onFiltersChange({ q: event.target.value })}
        />
      </div>
      <FilterPills
        label="Level"
        options={levelOptions}
        value={filters.level}
        onValueChange={(level) => onFiltersChange({ level })}
      />
      <p role="status" className="text-muted-foreground">
        Showing {visible.length} of {problems.length} problems
      </p>
      {visible.length ? (
        <DataTable label="Coding problems" columns={columns} rows={visible} getKey={({ id }) => id} />
      ) : (
        <EmptyState
          title="No problems match"
          actions={
            <Button type="button" variant="outline" onClick={onReset}>
              Show everything
            </Button>
          }
        />
      )}
    </section>
  );
}
