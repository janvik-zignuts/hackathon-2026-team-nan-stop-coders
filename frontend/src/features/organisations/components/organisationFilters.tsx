import { SearchIcon } from 'lucide-react';

import { SelectField, type SelectOption } from '@/components/selectField';
import { TextInput } from '@/components/textInput';

import { STATUS_DISPLAY } from '../status';
import { ORGANISATION_STATUSES, type OrganisationStatus } from '../types';

const ALL = 'all';

const OPTIONS: SelectOption<typeof ALL | OrganisationStatus>[] = [
  { value: ALL, label: 'All statuses' },
  ...ORGANISATION_STATUSES.map((value) => ({ value, label: STATUS_DISPLAY[value].label })),
];

type OrganisationFiltersProps = {
  search: string;
  status: OrganisationStatus | null;
  onSearchChange: (search: string) => void;
  onStatusChange: (status: OrganisationStatus | null) => void;
};

export function OrganisationFilters({ search, status, onSearchChange, onStatusChange }: OrganisationFiltersProps) {
  return (
    <div role="search" className="flex flex-wrap items-end justify-between gap-4">
      <TextInput
        type="search"
        label="Search by name or owner email"
        placeholder="Search organisations"
        startIcon={<SearchIcon />}
        maxLength={200}
        value={search}
        debounceMs={300}
        onValueChange={onSearchChange}
        containerClassName="min-w-0 flex-1 basis-64 sm:max-w-md"
      />
      <SelectField
        label="Status"
        options={OPTIONS}
        value={status ?? ALL}
        onValueChange={(value) => onStatusChange(value === ALL ? null : value)}
        containerClassName="sm:w-56"
      />
    </div>
  );
}
