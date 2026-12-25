'use client';

import { FilterPills } from '@/components/filterPills';
import { SelectField } from '@/components/selectField';

import { getTitle } from '../../display';
import type { Position } from '../../types';

type PositionPickerProps = { positions: readonly Position[]; value: string; onSelect: (positionId: string) => void };

/** Which position is being prepared. Nothing to choose with only one. */
export function PositionPicker({ positions, value, onSelect }: PositionPickerProps) {
  const options = positions.map((position) => ({
    value: position.job_id,
    label: `${getTitle(position)}${position.status === 'inactive' ? ' (not taking new people)' : ''}`,
  }));
  const index = options.findIndex((option) => option.value === value);

  if (options.length < 2) {
    return (
      <p>
        For <strong className="wrap-anywhere">{options[0]?.label}</strong>
      </p>
    );
  }
  if (options.length > 4) {
    return (
      <SelectField
        label={`Position ${index + 1} of ${options.length}`}
        options={options}
        value={value}
        onValueChange={(next) => next && next !== value && onSelect(next)}
        containerClassName="max-w-md"
      />
    );
  }
  return (
    <div className="flex flex-col gap-2">
      <p className="font-bold">
        Position {index + 1} of {options.length}
      </p>
      <FilterPills label="Position" options={options} value={value} onValueChange={onSelect} />
    </div>
  );
}
