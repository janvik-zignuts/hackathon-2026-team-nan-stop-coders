'use client';

import { SelectField, type SelectOption } from '@/components/selectField';
import { TextInput } from '@/components/textInput';
import { Button } from '@/components/ui/button';
import { FIRST_DAY, isDay, LAST_DAY, type AnalyticsFilters } from '@/lib/analyticsFilters';

const ALL = 'all';

type AnalyticsFilterBarProps = {
  /** What the filters change, for screen readers. */
  label: string;
  jobLabel: string;
  allJobsLabel: string;
  /** Leave it empty to hide the dropdown. */
  jobs: readonly SelectOption[];
  filters: AnalyticsFilters;
  onChange: (patch: Partial<AnalyticsFilters>) => void;
  onReset: () => void;
};

/** One job, and the days on which people applied. */
export function AnalyticsFilterBar({
  label,
  jobLabel,
  allJobsLabel,
  jobs,
  filters: { job_id: jobId, from, to },
  onChange,
  onReset,
}: AnalyticsFilterBarProps) {
  // One from the address that is not listed still needs a name, so the field is never blank.
  const isListed = !jobId || jobs.some(({ value }) => value === jobId);
  const options = [
    { value: ALL, label: allJobsLabel },
    ...(isListed ? [] : [{ value: jobId, label: `Selected ${jobLabel.toLowerCase()}` }]),
    ...jobs,
  ];

  // While a year is being typed the field holds days such as 0202-12-25. Those are not a choice yet.
  const changeDay = (key: 'from' | 'to') => (value: string) => {
    if (!value || isDay(value)) onChange({ [key]: value || null });
  };

  return (
    <div role="search" aria-label={label} className="flex flex-wrap items-end gap-4">
      {options.length > 1 && (
        <SelectField
          label={jobLabel}
          options={options}
          value={jobId ?? ALL}
          onValueChange={(value) => onChange({ job_id: value === ALL ? null : value })}
          containerClassName="sm:w-64"
        />
      )}
      <TextInput
        type="date"
        label="Applied from"
        min={FIRST_DAY}
        max={to ?? LAST_DAY}
        value={from ?? ''}
        debounceMs={300}
        onValueChange={changeDay('from')}
        containerClassName="min-w-40 flex-1 sm:w-48 sm:flex-none"
      />
      <TextInput
        type="date"
        label="Applied until"
        min={from ?? FIRST_DAY}
        max={LAST_DAY}
        value={to ?? ''}
        debounceMs={300}
        onValueChange={changeDay('to')}
        containerClassName="min-w-40 flex-1 sm:w-48 sm:flex-none"
      />
      {(jobId || from || to) && (
        <Button type="button" variant="ghost" onClick={onReset}>
          Clear filters
        </Button>
      )}
    </div>
  );
}
