'use client';

import { ChevronDownIcon, SearchIcon } from 'lucide-react';
import { useId, useState } from 'react';

import { FilterPills } from '@/components/filterPills';
import { Panel } from '@/components/panel';
import { SelectField, type SelectOption } from '@/components/selectField';
import { TextInput } from '@/components/textInput';
import { Button } from '@/components/ui/button';
import { CANDIDATE_SOURCES, sourceLabels, stageDisplay, STAGES } from '@/lib/candidateStage';
import { cn } from '@/lib/utils';

import { PERSON_TYPE_LABELS, RULE_DISPLAY } from '../display';
import type { PeopleFilters } from '../searchParams';
import { PERSON_TYPES, RULE_RESULTS, type CampaignJobOption } from '../types';

const ANY = 'any';

const STAGE_OPTIONS = [
  { value: ANY, label: 'Everyone' },
  ...STAGES.map((value) => ({ value, label: stageDisplay[value].label })),
] as const;
const RULE_OPTIONS = RULE_RESULTS.map((value) => ({ value, label: RULE_DISPLAY[value].label }));
const SOURCE_OPTIONS = CANDIDATE_SOURCES.map((value) => ({ value, label: sourceLabels[value] }));
const TYPE_OPTIONS = PERSON_TYPES.map((value) => ({ value, label: PERSON_TYPE_LABELS[value] }));
const SORT_OPTIONS = [
  { value: 'newest', label: 'Newest first' },
  { value: 'score', label: 'Highest score first' },
] as const;

type PeopleFilterBarProps = {
  filters: PeopleFilters;
  jobs: readonly CampaignJobOption[];
  /** The board has only the search and the position. */
  isBoard: boolean;
  canSortByScore: boolean;
  isFiltered: boolean;
  onChange: (patch: Partial<PeopleFilters>) => void;
  onClear: () => void;
};

export function PeopleFilterBar({
  filters,
  jobs,
  isBoard,
  canSortByScore,
  isFiltered,
  onChange,
  onClear,
}: PeopleFilterBarProps) {
  const id = useId();
  const moreCount = [
    filters.rule_result,
    filters.source,
    filters.candidate_type,
    filters.candidate_source,
    filters.on_hold !== null,
    filters.needs_action !== null,
    filters.include_withdrawn,
  ].filter(Boolean).length;
  // A link with one of these filters opens them, so nobody wonders why people are missing.
  const [isOpen, setIsOpen] = useState(moreCount > 0);

  return (
    <Panel as="div" tone="muted" role="search" aria-label="Find people">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_minmax(0,1fr)]">
        <TextInput
          type="search"
          label="Search by name or email"
          placeholder="Search people"
          startIcon={<SearchIcon />}
          maxLength={200}
          value={filters.search}
          debounceMs={300}
          onValueChange={(search) => onChange({ search })}
          containerClassName="sm:max-xl:col-span-2"
        />
        <ChoiceFilter
          label="Position"
          anyLabel="Every position"
          options={jobs.map((job) => ({ value: job.id, label: job.title || 'Position without a name' }))}
          value={filters.job_id || null}
          onChange={(job_id) => onChange({ job_id: job_id ?? '' })}
        />
        {!isBoard && canSortByScore && (
          <SelectField
            label="Order"
            options={SORT_OPTIONS}
            value={filters.sort}
            onValueChange={(sort) => sort && onChange({ sort })}
          />
        )}
      </div>

      {!isBoard && (
        <>
          <FilterPills
            label="Filter by status"
            options={STAGE_OPTIONS}
            value={filters.stage ?? ANY}
            onValueChange={(stage) => onChange({ stage: stage === ANY ? null : stage })}
          />
          <div
            id={id}
            hidden={!isOpen}
            className="grid animate-in gap-4 duration-200 fade-in motion-reduce:animate-none sm:grid-cols-2 xl:grid-cols-3"
          >
            <ChoiceFilter
              label="Who can apply"
              options={RULE_OPTIONS}
              value={filters.rule_result}
              onChange={(rule_result) => onChange({ rule_result })}
            />
            <ChoiceFilter
              label="Applied through"
              options={SOURCE_OPTIONS}
              value={filters.source}
              onChange={(source) => onChange({ source })}
            />
            <YesNoFilter
              label="Needs your team"
              yes="Needs an action"
              no="Nothing to do"
              value={filters.needs_action}
              onChange={(needs_action) => onChange({ needs_action })}
            />
            <YesNoFilter
              label="On hold"
              yes="On hold"
              no="Not on hold"
              value={filters.on_hold}
              onChange={(on_hold) => onChange({ on_hold })}
            />
            <ChoiceFilter
              label="First came to you"
              options={TYPE_OPTIONS}
              value={filters.candidate_type}
              onChange={(candidate_type) => onChange({ candidate_type })}
            />
            <ChoiceFilter
              label="First came through"
              options={SOURCE_OPTIONS}
              value={filters.candidate_source}
              onChange={(candidate_source) => onChange({ candidate_source })}
            />
            <label className="flex min-h-12 items-center gap-3 font-bold sm:col-span-full">
              <input
                type="checkbox"
                className="size-6 shrink-0 accent-primary"
                checked={filters.include_withdrawn}
                onChange={(event) => onChange({ include_withdrawn: event.target.checked })}
              />
              Also show people whose data was removed
            </label>
          </div>
        </>
      )}

      {(!isBoard || isFiltered) && (
        <div className="flex flex-wrap gap-2">
          {!isBoard && (
            <Button
              type="button"
              variant="ghost"
              aria-expanded={isOpen}
              aria-controls={id}
              onClick={() => setIsOpen(!isOpen)}
            >
              <ChevronDownIcon
                aria-hidden
                className={cn('transition-transform motion-reduce:transition-none', isOpen && 'rotate-180')}
              />
              {isOpen ? 'Fewer filters' : `More filters${moreCount ? ` (${moreCount} on)` : ''}`}
            </Button>
          )}
          {isFiltered && (
            <Button type="button" variant="ghost" onClick={onClear}>
              Clear filters
            </Button>
          )}
        </div>
      )}
    </Panel>
  );
}

function ChoiceFilter<V extends string>({
  label,
  anyLabel = 'Any',
  options,
  value,
  onChange,
}: {
  label: string;
  anyLabel?: string;
  options: readonly SelectOption<V>[];
  value: V | null;
  onChange: (value: V | null) => void;
}) {
  return (
    <SelectField<V | typeof ANY>
      label={label}
      options={[{ value: ANY, label: anyLabel }, ...options]}
      value={value ?? ANY}
      placeholder={anyLabel}
      onValueChange={(next) => onChange(next === ANY ? null : next)}
    />
  );
}

function YesNoFilter({
  label,
  yes,
  no,
  value,
  onChange,
}: {
  label: string;
  yes: string;
  no: string;
  value: boolean | null;
  onChange: (value: boolean | null) => void;
}) {
  return (
    <ChoiceFilter<'yes' | 'no'>
      label={label}
      options={[
        { value: 'yes', label: yes },
        { value: 'no', label: no },
      ]}
      value={value === null ? null : value ? 'yes' : 'no'}
      onChange={(next) => onChange(next === null ? null : next === 'yes')}
    />
  );
}
