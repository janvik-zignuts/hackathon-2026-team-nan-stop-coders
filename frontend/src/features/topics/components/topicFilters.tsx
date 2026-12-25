import { SearchIcon } from 'lucide-react';

import { SelectField, type SelectOption } from '@/components/selectField';
import { TextInput } from '@/components/textInput';

import { FIELD_OPTIONS, LEVEL_OPTIONS } from '../labels';
import type { TopicLevel, WorkField } from '../types';

const ALL = 'all';

const FIELDS: SelectOption<typeof ALL | WorkField>[] = [{ value: ALL, label: 'All fields' }, ...FIELD_OPTIONS];
const LEVELS: SelectOption<typeof ALL | TopicLevel>[] = [{ value: ALL, label: 'All levels' }, ...LEVEL_OPTIONS];

type TopicFiltersProps = {
  search: string;
  field: WorkField | null;
  level: TopicLevel | null;
  onChange: (patch: { search?: string | null; field?: WorkField | null; level?: TopicLevel | null }) => void;
};

export function TopicFilters({ search, field, level, onChange }: TopicFiltersProps) {
  return (
    <div role="search" className="flex flex-wrap items-end gap-4">
      <TextInput
        type="search"
        label="Search topics"
        placeholder="Search topics"
        startIcon={<SearchIcon />}
        maxLength={200}
        value={search}
        debounceMs={300}
        onValueChange={(value) => onChange({ search: value || null })}
        containerClassName="min-w-0 flex-1 basis-64"
      />
      <SelectField
        label="Field"
        options={FIELDS}
        value={field ?? ALL}
        onValueChange={(value) => onChange({ field: value === ALL ? null : value })}
        containerClassName="sm:w-56"
      />
      <SelectField
        label="Level"
        options={LEVELS}
        value={level ?? ALL}
        onValueChange={(value) => onChange({ level: value === ALL ? null : value })}
        containerClassName="sm:w-40"
      />
    </div>
  );
}
