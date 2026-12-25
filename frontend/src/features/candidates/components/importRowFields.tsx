import { useId, type ComponentProps } from 'react';

import { SelectBox, toOptions } from '@/components/selectBox';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';

import { EXPERIENCE_LEVELS, NOTICE_PERIODS } from '../schema';
import type { ImportRow } from '../types';

type TextColumn = Exclude<keyof ImportRow, 'key'>;

type ImportRowFieldsProps = {
  row: ImportRow;
  /** How the row is called, such as the candidate's name. */
  title: string;
  jobTitles: string[];
  onChange: (patch: Partial<ImportRow>) => void;
  onClose: () => void;
};

/** Every detail of one imported row. Changes apply while typing. */
export function ImportRowFields({ row, title, jobTitles, onChange, onClose }: ImportRowFieldsProps) {
  const id = useId();

  const text = (column: TextColumn, label: string, type: ComponentProps<'input'>['type'] = 'text') => (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={`${id}-${column}`}>{label}</Label>
      <Input
        id={`${id}-${column}`}
        type={type}
        autoComplete="off"
        value={row[column]}
        onChange={(event) => onChange({ [column]: event.target.value })}
      />
    </div>
  );

  const select = (column: TextColumn, label: string, choices: readonly string[]) => (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={`${id}-${column}`}>{label}</Label>
      <SelectBox
        id={`${id}-${column}`}
        options={toOptions(choices)}
        // A value the file spelled differently counts as not chosen.
        value={choices.includes(row[column]) ? row[column] : ''}
        onValueChange={(value) => onChange({ [column]: value })}
      />
    </div>
  );

  return (
    <div role="group" aria-label={`Details of ${title}`} className="flex flex-col gap-4 font-normal">
      <div className="grid grid-cols-[repeat(auto-fit,minmax(min(16.25rem,100%),1fr))] gap-4">
        {text('name', 'Full name')}
        {text('email', 'Email', 'email')}
        {text('phone', 'Phone', 'tel')}
        {text('city', 'City')}
        {select('job', 'Position', jobTitles)}
        {select('experience', 'Experience', EXPERIENCE_LEVELS)}
        {text('role', 'Current role')}
        {text('company', 'Current company')}
        {select('notice', 'Can start in', NOTICE_PERIODS)}
      </div>
      {text('skills', 'Skills, with commas between them')}
      <Button type="button" variant="outline" className="self-start" onClick={onClose}>
        Close details
      </Button>
    </div>
  );
}
