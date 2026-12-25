import { ChevronDownIcon, FunnelIcon, XIcon } from 'lucide-react';
import { useId } from 'react';

import { SelectBox, type SelectOption } from '@/components/selectBox';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Field, FieldLabel } from '@/components/ui/field';
import { Popover, PopoverClose, PopoverContent, PopoverTitle, PopoverTrigger } from '@/components/ui/popover';

import { CANDIDATE_STAGE_FILTERS, type CandidateFilters } from '../searchParams';

const STAGE_LABELS: Record<(typeof CANDIDATE_STAGE_FILTERS)[number], string> = {
  all: 'All',
  interview: 'Interview',
  selected: 'Shortlisted',
  rejected: 'Rejected',
};

const STAGE_OPTIONS = CANDIDATE_STAGE_FILTERS.map((stage) => ({ value: stage, label: STAGE_LABELS[stage] }));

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
  // Shortlisted and rejected people are closed, so those two filters always include them.
  const canShowClosed = filters.stage !== 'selected' && filters.stage !== 'rejected';
  const activeCount = [
    filters.stage !== 'all',
    !!filters.job_id,
    filters.type !== 'all',
    filters.sort !== 'newest',
    canShowClosed && filters.closed,
  ].filter(Boolean).length;

  return (
    <Popover>
      <PopoverTrigger render={<Button type="button" variant="outline" size="lg" />}>
        <FunnelIcon aria-hidden />
        Filter
        {activeCount > 0 && (
          <Badge>
            {activeCount}
            <span className="sr-only"> applied</span>
          </Badge>
        )}
        <ChevronDownIcon aria-hidden />
      </PopoverTrigger>
      <PopoverContent sideOffset={8} collisionPadding={16} className="flex w-80 flex-col gap-3 rounded-lg p-4 sm:w-112">
        <PopoverTitle>Filters</PopoverTitle>
        <div className="grid gap-3 sm:grid-cols-2">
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
        </div>
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-t pt-3">
          {canShowClosed && (
            <label className="flex min-h-11 items-center gap-3 font-bold">
              <input
                type="checkbox"
                className="size-6 shrink-0 accent-primary"
                checked={filters.closed}
                onChange={(event) => onFiltersChange({ closed: event.target.checked })}
              />
              Show closed too
            </label>
          )}
          <div className="ml-auto flex gap-2">
            <Button
              type="button"
              variant="ghost"
              disabled={activeCount === 0}
              focusableWhenDisabled
              onClick={() => onFiltersChange({ stage: 'all', job_id: '', type: 'all', sort: 'newest', closed: false })}
            >
              Clear
            </Button>
            <PopoverClose render={<Button type="button" />}>Done</PopoverClose>
          </div>
        </div>
        {/* Last in the page, so that opening focuses the first filter and not this button. */}
        <PopoverClose render={<Button type="button" variant="ghost" size="icon" className="absolute top-2 right-2" />}>
          <XIcon aria-hidden />
          <span className="sr-only">Close</span>
        </PopoverClose>
      </PopoverContent>
    </Popover>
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
