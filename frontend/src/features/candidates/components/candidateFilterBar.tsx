import { useId } from 'react';

import { FilterPopover } from '@/components/filterPopover';
import { SelectBox, type SelectOption } from '@/components/selectBox';
import { Field, FieldLabel } from '@/components/ui/field';
import { getStageDisplay } from '@/lib/candidateStage';

import { CANDIDATE_STAGE_FILTERS, type CandidateFilters } from '../searchParams';

/** "Added" is what the status of someone without a round says in the list. */
const STAGE_LABELS: Partial<Record<CandidateFilters['stage'], string>> = { all: 'All', applied: 'Added' };
const STAGE_OPTIONS = CANDIDATE_STAGE_FILTERS.map((stage) => ({
  value: stage,
  label: STAGE_LABELS[stage] ?? getStageDisplay(stage).label,
}));

const TYPE_OPTIONS = [
  { value: 'all', label: 'Everyone' },
  { value: 'NORMAL', label: 'Added directly' },
  { value: 'CAMPAIGN', label: 'From a campaign' },
] as const satisfies readonly { value: CandidateFilters['type']; label: string }[];

const SORT_OPTIONS = [
  { value: 'newest', label: 'Newest first' },
  { value: 'name', label: 'Name, A to Z' },
] as const satisfies readonly { value: CandidateFilters['sort']; label: string }[];

type CandidateFilterBarProps = {
  /** The positions to choose from, without "All positions". */
  positions: readonly SelectOption[];
  filters: CandidateFilters;
  onFiltersChange: (patch: Partial<CandidateFilters>) => void;
};

/** The button beside the search that holds every filter of the candidates list. A choice applies at once. */
export function CandidateFilterBar({ positions, filters, onFiltersChange }: CandidateFilterBarProps) {
  // Selected and rejected people are closed, so those two filters always include them.
  const canShowClosed = filters.stage !== 'selected' && filters.stage !== 'rejected';
  const activeCount = [
    filters.stage !== 'all',
    !!filters.job_id,
    filters.type !== 'all',
    filters.sort !== 'newest',
    canShowClosed && filters.closed,
  ].filter(Boolean).length;

  return (
    <FilterPopover
      activeCount={activeCount}
      onClear={() => onFiltersChange({ stage: 'all', job_id: '', type: 'all', sort: 'newest', closed: false })}
      toggle={
        canShowClosed && (
          <label className="flex min-h-11 items-center gap-3 font-bold">
            <input
              type="checkbox"
              className="size-6 shrink-0 accent-primary"
              checked={filters.closed}
              onChange={(event) => onFiltersChange({ closed: event.target.checked })}
            />
            Show closed too
          </label>
        )
      }
    >
      <FilterSelect
        label="Status"
        options={STAGE_OPTIONS}
        value={filters.stage}
        onValueChange={(stage) => onFiltersChange({ stage })}
      />
      <FilterSelect
        label="Position"
        options={[{ value: '', label: 'All positions' }, ...positions]}
        value={filters.job_id}
        onValueChange={(job_id) => onFiltersChange({ job_id })}
      />
      <FilterSelect
        label="How they came in"
        options={TYPE_OPTIONS}
        value={filters.type}
        onValueChange={(type) => onFiltersChange({ type })}
      />
      <FilterSelect
        label="Order"
        options={SORT_OPTIONS}
        value={filters.sort}
        onValueChange={(sort) => onFiltersChange({ sort })}
      />
    </FilterPopover>
  );
}

function FilterSelect<V extends string>({
  label,
  options,
  value,
  onValueChange,
}: {
  label: string;
  options: readonly { value: V; label: string }[];
  value: V;
  onValueChange: (value: V) => void;
}) {
  const id = useId();
  return (
    <Field>
      <FieldLabel htmlFor={id}>{label}</FieldLabel>
      <SelectBox
        id={id}
        options={options}
        value={value}
        placeholder={options[0].label}
        onValueChange={(next) => {
          const option = options.find((item) => item.value === next);
          if (option) onValueChange(option.value);
        }}
      />
    </Field>
  );
}
