'use client';

import { Controller, useFormContext } from 'react-hook-form';

import { Checkbox } from '@/components/ui/checkbox';
import { FieldDescription, FieldLegend, FieldSet } from '@/components/ui/field';

import { OPTIONAL_MODULES } from '../modules';

/** The `modules` field of the invite and approve forms. Use inside FormProvider. */
export function ModuleCheckboxes() {
  const { control } = useFormContext<{ modules: string[] }>();

  return (
    <Controller
      control={control}
      name="modules"
      render={({ field }) => (
        <FieldSet className="gap-3">
          <FieldLegend variant="label">Modules</FieldLegend>
          <FieldDescription>Dashboard, team and settings are always on.</FieldDescription>
          <div className="grid gap-2 sm:grid-cols-2 md:grid-cols-3">
            {OPTIONAL_MODULES.map(({ code, name }) => (
              <label
                key={code}
                className="flex min-h-12 cursor-pointer items-center gap-3 rounded-lg border px-3 font-bold transition-colors hover:bg-muted has-data-checked:border-primary has-data-checked:bg-secondary"
              >
                <Checkbox
                  className="bg-background"
                  checked={field.value.includes(code)}
                  onCheckedChange={(checked) =>
                    field.onChange(checked ? [...field.value, code] : field.value.filter((value) => value !== code))
                  }
                />
                {name}
              </label>
            ))}
          </div>
        </FieldSet>
      )}
    />
  );
}
