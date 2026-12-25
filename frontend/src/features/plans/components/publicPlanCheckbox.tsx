'use client';

import { useId } from 'react';
import { Controller, useFormContext } from 'react-hook-form';

import { Checkbox } from '@/components/ui/checkbox';

/** The `is_public` field of the plan form. Use inside FormProvider. */
export function PublicPlanCheckbox({ disabled }: { disabled?: boolean }) {
  const id = useId();
  const { control } = useFormContext<{ is_public: boolean }>();

  return (
    <Controller
      control={control}
      name="is_public"
      render={({ field }) => (
        <label className="flex min-h-12 cursor-pointer items-start gap-3 rounded-lg border p-3 has-data-checked:border-primary has-data-checked:bg-secondary">
          <Checkbox
            className="bg-background"
            checked={field.value}
            disabled={disabled}
            onCheckedChange={field.onChange}
            onBlur={field.onBlur}
            aria-describedby={`${id}-help`}
          />
          <span>
            <span className="block font-bold">Offer this plan to organisations</span>
            <span id={`${id}-help`} className="block text-sm text-muted-foreground">
              Off: a custom plan that only you can give.
            </span>
          </span>
        </label>
      )}
    />
  );
}
