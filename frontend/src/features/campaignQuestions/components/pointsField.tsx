import { PlusIcon, XIcon } from 'lucide-react';
import { useFieldArray, useFormContext, useFormState } from 'react-hook-form';

import { TextField } from '@/components/form/textField';
import { Button } from '@/components/ui/button';
import { FieldDescription, FieldError, FieldLegend, FieldSet } from '@/components/ui/field';

import { MAX_POINTS, MAX_SHORT_TEXT } from '../limits';

type PointsInput = { expected_points: { text: string }[] };

/** The points of a good answer, one row each. Both question forms have this field. Use inside FormProvider. */
export function PointsField() {
  const { control, getFieldState } = useFormContext<PointsInput>();
  const formState = useFormState<PointsInput>({ name: 'expected_points' });
  const { error } = getFieldState('expected_points', formState);
  const { fields, append, remove } = useFieldArray({ control, name: 'expected_points' });

  return (
    <FieldSet className="gap-3">
      <FieldLegend className="mb-0">
        What a good answer covers <span className="font-normal text-muted-foreground">(optional)</span>
      </FieldLegend>
      <FieldDescription>Answers are marked against these points. Candidates never see them.</FieldDescription>
      {fields.map((field, index) => (
        <div key={field.id} className="flex items-start gap-2">
          <TextField<PointsInput>
            name={`expected_points.${index}.text`}
            label={`Point ${index + 1}`}
            hideLabel
            autoComplete="off"
            maxLength={MAX_SHORT_TEXT}
            containerClassName="min-w-0 flex-1"
          />
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label={`Remove point ${index + 1}`}
            onClick={() => remove(index)}
          >
            <XIcon aria-hidden />
          </Button>
        </div>
      ))}
      <FieldError errors={[error?.root ?? error]} />
      {fields.length < MAX_POINTS && (
        <Button type="button" variant="outline" className="self-start" onClick={() => append({ text: '' })}>
          <PlusIcon aria-hidden />
          Add a point
        </Button>
      )}
    </FieldSet>
  );
}
