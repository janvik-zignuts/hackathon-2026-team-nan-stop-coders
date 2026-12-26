'use client';

import { useController } from 'react-hook-form';

import { TextAreaField } from '@/components/form/textAreaField';

import { MAX_BRIEF, type RoundsInput } from '../../schema';
import type { WorkTaskContent } from '../../types';
import { HandInFields } from './handInFields';

type RoundTaskFieldsProps = { index: number; saved: WorkTaskContent | null };

/** The start of a work task, in Rounds. The coding problems, files and scoring follow in "Questions and tasks". */
export function RoundTaskFields({ index, saved }: RoundTaskFieldsProps) {
  const ways = useController<RoundsInput, `rounds.${number}.task.submit_as`>({
    name: `rounds.${index}.task.submit_as`,
  });
  const types = useController<RoundsInput, `rounds.${number}.task.file_types`>({
    name: `rounds.${index}.task.file_types`,
  });
  const isChosen = ways.field.value.length > 0;

  return (
    <>
      <HandInFields
        ways={ways.field.value}
        onWaysChange={ways.field.onChange}
        fileTypes={types.field.value}
        onFileTypesChange={types.field.onChange}
        saved={saved}
        description={
          saved
            ? undefined
            : 'Choose one or more. Any one of them is enough. Or leave this and the text empty, and prepare the task with AI in the next step.'
        }
        error={ways.fieldState.error}
        isReadOnly={false}
      />
      <TextAreaField<RoundsInput>
        name={`rounds.${index}.task.brief`}
        label="What people have to do"
        description="People read this before they start. You add coding problems, files and the scoring guide in the next step."
        rows={4}
        maxLength={MAX_BRIEF}
        isOptional={!saved && !isChosen}
        required={!!saved || isChosen}
      />
    </>
  );
}
