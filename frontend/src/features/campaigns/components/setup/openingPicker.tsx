'use client';

import { useId } from 'react';

import { SelectBox } from '@/components/selectBox';
import { Field, FieldDescription, FieldLabel } from '@/components/ui/field';

import { useOpenings } from '../../api/hooks/useOpenings';
import { errorText } from '../../display';
import type { Opening } from '../../types';

type OpeningPickerProps = {
  /** Openings that are in the campaign already. */
  usedIds: string[];
  isDisabled: boolean;
  onPick: (opening: Opening) => void;
};

/** Adds a job that is already in Openings, so nobody types its details again. */
export function OpeningPicker({ usedIds, isDisabled, onPick }: OpeningPickerProps) {
  const id = useId();
  const openings = useOpenings();
  const free = openings.data?.items.filter((item) => item.status !== 'closed' && !usedIds.includes(item.id)) ?? [];
  if (openings.data && !free.length) return null;

  return (
    <Field className="max-w-md">
      <FieldLabel htmlFor={id}>Add a job from Openings</FieldLabel>
      <SelectBox
        id={id}
        value=""
        placeholder={openings.isPending ? 'Loading openings…' : 'Choose an opening'}
        disabled={isDisabled || !free.length}
        aria-describedby={`${id}-description`}
        options={free.map((item) => ({ value: item.id, label: item.title || 'Untitled opening' }))}
        onValueChange={(value) => {
          const opening = free.find((item) => item.id === value);
          if (opening) onPick(opening);
        }}
      />
      <FieldDescription id={`${id}-description`}>
        {openings.error ? errorText(openings.error) : 'Its details are used as they are.'}
      </FieldDescription>
    </Field>
  );
}
