import { SearchIcon } from 'lucide-react';

import { FilterPills } from '@/components/filterPills';
import { TextInput } from '@/components/textInput';

import type { UserStatus } from '../types';

const STATUS_OPTIONS = [
  { value: 'all', label: 'All' },
  { value: 'active', label: 'Active' },
  { value: 'inactive', label: 'Deactivated' },
] as const satisfies readonly { value: UserStatus | 'all'; label: string }[];

type UserFiltersProps = {
  search: string;
  status: UserStatus | null;
  onSearchChange: (search: string) => void;
  onStatusChange: (status: UserStatus | null) => void;
};

export function UserFilters({ search, status, onSearchChange, onStatusChange }: UserFiltersProps) {
  return (
    <div role="search" className="flex flex-wrap items-end gap-4">
      <TextInput
        type="search"
        label="Search by name, email or organisation"
        placeholder="Search users"
        startIcon={<SearchIcon />}
        maxLength={200}
        value={search}
        debounceMs={300}
        onValueChange={onSearchChange}
        containerClassName="min-w-0 flex-1 basis-64 sm:max-w-md"
      />
      <FilterPills
        label="Filter by status"
        options={STATUS_OPTIONS}
        value={status ?? 'all'}
        onValueChange={(value) => onStatusChange(value === 'all' ? null : value)}
      />
    </div>
  );
}
