import { SearchIcon } from 'lucide-react';

import { SelectField, type SelectOption } from '@/components/selectField';
import { TextInput } from '@/components/textInput';

import { TYPE_OPTIONS } from '../labels';
import type { QuestionType } from '../types';

const ALL = 'all';
const TYPES: SelectOption<typeof ALL | QuestionType>[] = [{ value: ALL, label: 'All kinds' }, ...TYPE_OPTIONS];

export type SavedQuestionFilterValues = { search: string; type: QuestionType | null };

type SavedQuestionFiltersProps = SavedQuestionFilterValues & {
  onChange: (patch: Partial<SavedQuestionFilterValues>) => void;
};

export function SavedQuestionFilters({ search, type, onChange }: SavedQuestionFiltersProps) {
  return (
    <div role="search" className="flex flex-wrap items-end gap-4">
      <TextInput
        type="search"
        label="Search saved questions"
        placeholder="Question or skill"
        startIcon={<SearchIcon />}
        maxLength={200}
        value={search}
        debounceMs={300}
        onValueChange={(value) => onChange({ search: value })}
        containerClassName="min-w-0 flex-1 basis-56"
      />
      <SelectField
        label="Kind of question"
        options={TYPES}
        value={type ?? ALL}
        onValueChange={(value) => onChange({ type: value === ALL ? null : value })}
        containerClassName="sm:w-56"
      />
    </div>
  );
}
