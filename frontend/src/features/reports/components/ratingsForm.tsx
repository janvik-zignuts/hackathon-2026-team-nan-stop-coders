'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useState } from 'react';
import { FormProvider, useForm } from 'react-hook-form';

import { ConfirmDialog } from '@/components/confirmDialog';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { TextAreaField } from '@/components/form/textAreaField';
import { Button } from '@/components/ui/button';
import { FieldError } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { notify } from '@/lib/notify';

import { useRate } from '../api/hooks/useRate';
import { LEVELS } from '../labels';
import { ratingsSchema, type RatingsInput } from '../schema';
import type { Ratings } from '../types';

/** One rating for each skill. The API takes them once and never changes them. */
export function RatingsForm({ applicationId, skills }: { applicationId: string; skills: Ratings['skills'] }) {
  const rate = useRate(applicationId);
  const form = useForm<RatingsInput>({
    resolver: zodResolver(ratingsSchema),
    mode: 'all',
    defaultValues: { ratings: skills.map(({ skill_id }) => ({ skill_id, value: '', note: '' })) },
  });
  const [toConfirm, setToConfirm] = useState<RatingsInput | null>(null);

  const save = async (values: RatingsInput) => {
    try {
      await rate.mutateAsync(
        values.ratings.map(({ skill_id, value, note }) => ({ skill_id, value: Number(value), note })),
      );
      notify.success('Your ratings are saved.');
    } catch (error) {
      applyServerErrors(error, ['ratings'], form.setError);
    }
    setToConfirm(null);
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(setToConfirm)}>
        <FormFields>
          <div className="flex flex-col gap-6">
            {skills.map(({ skill_id, name }, index) => {
              const error = form.formState.errors.ratings?.[index]?.value;
              return (
                <fieldset key={skill_id} className="flex min-w-0 flex-col gap-3">
                  <legend className="mb-2 font-bold wrap-anywhere">{name}</legend>
                  <div className="flex flex-wrap gap-2">
                    {LEVELS.map((label, level) => (
                      <label
                        key={label}
                        className="flex min-h-11 cursor-pointer items-center gap-2 rounded-full border px-4 transition-colors has-checked:border-primary has-checked:bg-secondary motion-reduce:transition-none"
                      >
                        <input
                          type="radio"
                          value={level + 1}
                          className="size-5 shrink-0 accent-primary"
                          aria-describedby={error ? `rating-${skill_id}-error` : undefined}
                          {...form.register(`ratings.${index}.value`)}
                        />
                        {level + 1}, {label.toLowerCase()}
                      </label>
                    ))}
                  </div>
                  <FieldError id={`rating-${skill_id}-error`} errors={[error]} />
                  <TextAreaField<RatingsInput>
                    name={`ratings.${index}.note`}
                    label={`Why this rating for ${name}`}
                    isOptional
                    rows={2}
                    maxLength={2000}
                  />
                </fieldset>
              );
            })}
            <FormError />
            <Button type="submit" className="self-start">
              Save my ratings
            </Button>
          </div>
        </FormFields>
      </form>
      <ConfirmDialog
        open={!!toConfirm}
        onOpenChange={(open) => !open && setToConfirm(null)}
        title="Save your ratings?"
        description="They are final. You cannot change them later."
        confirmLabel="Save my ratings"
        confirmVariant="default"
        isConfirming={rate.isPending}
        onConfirm={() => toConfirm && void save(toConfirm)}
      />
    </FormProvider>
  );
}
