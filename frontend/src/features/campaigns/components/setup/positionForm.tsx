'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm, useFormState } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { Note } from '@/components/note';
import { ApiError } from '@/lib/api/errors';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { EMPLOYMENT_LABELS } from '../../display';
import {
  MIN_DESCRIPTION,
  fixedPositionSchema,
  positionFields,
  positionSchema,
  toPositionInput,
  type PositionFormInput as Input,
  type PositionFormOutput,
} from '../../schema';
import { EMPLOYMENT_TYPES, type Position } from '../../types';
import { TagsField } from './tagsField';

const EMPLOYMENT_OPTIONS = [
  { value: '', label: 'Not set' },
  ...EMPLOYMENT_TYPES.map((value) => ({ value, label: EMPLOYMENT_LABELS[value] })),
];

/** The API names a field by its place in the list: "jobs.2.title" is "title" here. */
const forOnePosition = (error: unknown) =>
  error instanceof ApiError
    ? new ApiError(
        error.status,
        error.message,
        Object.fromEntries(
          Object.entries(error.fieldErrors).map(([name, text]) => [name.replace(/^jobs(\.\d+)?\.?/, ''), text]),
        ),
        error.requestId,
        error.data,
      )
    : error;

type PositionFormProps = {
  /** Null for a new one. */
  position: Position | null;
  onSubmit: (values: PositionFormOutput) => Promise<unknown>;
};

/** Inside a `Modal`. */
export function PositionForm({ position, onSubmit }: PositionFormProps) {
  const isFixed = !!position && !position.can_edit;
  const form = useForm<Input, unknown, PositionFormOutput>({
    resolver: zodResolver(isFixed ? fixedPositionSchema : positionSchema),
    defaultValues: toPositionInput(position),
    mode: 'all',
  });

  const save = async (values: PositionFormOutput) => {
    try {
      await onSubmit(values);
    } catch (error) {
      applyServerErrors(forOnePosition(error), positionFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(save)}>
        <FormFields>
          <div className="flex flex-col gap-5 pb-5">
            {isFixed && (
              <Note>
                Someone applied for this position, or another campaign uses it. Only{' '}
                {position.can_edit_title ? 'the title and ' : ''}the number of openings can change here.
              </Note>
            )}
            <div className="grid items-start gap-4 sm:grid-cols-[minmax(0,1fr)_9rem]">
              <TextField<Input>
                name="title"
                label="Position title"
                placeholder="Backend developer"
                autoComplete="off"
                maxLength={255}
                required
                disabled={isFixed && !position.can_edit_title}
              />
              <TextField<Input> name="openings" label="Openings" inputMode="numeric" autoComplete="off" required />
            </div>
            <TextAreaField<Input>
              name="description"
              label="Job description"
              rows={6}
              disabled={isFixed}
              description={`What the person will do and needs to know. AI and publishing need ${MIN_DESCRIPTION} characters or more.`}
            />
            <TagsField<Input>
              name="requirements"
              label="Must have (optional)"
              placeholder="Two years with Python"
              description="What a person must have. AI makes these must-have skills. Press Enter after each one."
              disabled={isFixed}
            />
            <div className="grid items-start gap-4 sm:grid-cols-2">
              <TextField<Input>
                name="industry"
                label="Industry (optional)"
                autoComplete="off"
                maxLength={200}
                disabled={isFixed}
              />
              <TextField<Input>
                name="department"
                label="Department (optional)"
                autoComplete="off"
                maxLength={100}
                disabled={isFixed}
              />
              <SelectField<Input>
                name="employment_type"
                label="Employment type"
                isOptional
                placeholder="Not set"
                options={EMPLOYMENT_OPTIONS}
                disabled={isFixed}
              />
              <TextField<Input>
                name="experience_min"
                label="Lowest experience, in years (optional)"
                inputMode="decimal"
                autoComplete="off"
                disabled={isFixed}
              />
              <TextField<Input>
                name="experience_max"
                label="Highest experience, in years (optional)"
                inputMode="decimal"
                autoComplete="off"
                disabled={isFixed}
              />
            </div>
            <FormError />
          </div>
        </FormFields>
        <Footer label={position ? 'Save position' : 'Add position'} />
      </form>
    </FormProvider>
  );
}

function Footer({ label }: { label: string }) {
  const { isSubmitting } = useFormState();
  return (
    <ModalFooter isBusy={isSubmitting}>
      <ModalCancel />
      <SubmitButton pendingLabel="Saving…">{label}</SubmitButton>
    </ModalFooter>
  );
}
