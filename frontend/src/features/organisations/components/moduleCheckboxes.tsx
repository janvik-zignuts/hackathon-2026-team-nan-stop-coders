'use client';

import { Controller, useFormContext } from 'react-hook-form';

import { Checkbox } from '@/components/ui/checkbox';
import { FieldDescription, FieldLegend, FieldSet } from '@/components/ui/field';

import { OPTIONAL_MODULES } from '../modules';

type ModuleOption = { code: string; name: string; is_core?: boolean };

/**
 * The `modules` field. Use inside FormProvider. The invite form uses the fallback list, because no company
 * exists yet; an organisation's own list comes from the API, with its core modules locked on.
 */
export function ModuleCheckboxes({ modules = OPTIONAL_MODULES }: { modules?: readonly ModuleOption[] }) {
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
            {modules.map(({ code, name, is_core }) => (
              <label
                key={code}
                className="flex min-h-12 cursor-pointer items-center gap-3 rounded-lg border px-3 font-bold transition-colors hover:bg-muted has-data-checked:border-primary has-data-checked:bg-secondary"
              >
                <Checkbox
                  className="bg-background"
                  checked={is_core || field.value.includes(code)}
                  disabled={is_core}
                  onCheckedChange={(checked) =>
                    field.onChange(checked ? [...field.value, code] : field.value.filter((value) => value !== code))
                  }
                />
                <span className="min-w-0 wrap-break-word">
                  {name}
                  {is_core && <span className="block font-normal text-muted-foreground">Always on</span>}
                </span>
              </label>
            ))}
          </div>
        </FieldSet>
      )}
    />
  );
}
