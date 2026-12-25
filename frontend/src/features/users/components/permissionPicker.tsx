import { Checkbox } from '@/components/ui/checkbox';

import { ACCESS_LEVELS, getLevelOptions, getWriteSummary, LEVEL_LABELS, setPermissions } from '../access';
import type { ModuleOption } from '../types';

type PermissionPickerProps = {
  modules: readonly ModuleOption[];
  value: readonly string[];
  /** Omit to show the permissions without a way to change them. */
  onChange?: (value: string[]) => void;
};

const CELL = 'w-14 px-1 text-center align-middle sm:w-20';

/** A row for each module with Read, Write and Delete. A dash means that the module has no such action. */
export function PermissionPicker({ modules, value, onChange }: PermissionPickerProps) {
  const selected = new Set(value);

  return (
    <div className="overflow-hidden rounded-xl border bg-card">
      <table className="w-full border-collapse text-left">
        <caption className="sr-only">Access of each module</caption>
        <thead className="bg-muted text-sm">
          <tr>
            <th scope="col" className="px-4 py-2.5 font-bold">
              Module
            </th>
            {ACCESS_LEVELS.map((level) => (
              <th key={level} scope="col" className={`${CELL} py-2.5 font-bold`}>
                {LEVEL_LABELS[level]}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {modules.map((module) => {
            const write = getWriteSummary(module);
            return (
              <tr key={module.code} className="border-t">
                <th scope="row" className="px-4 py-3 font-normal">
                  <span className="block font-bold">{module.name}</span>
                  <span className="block text-sm text-muted-foreground">
                    {write ? `Write lets them ${write}` : 'View only'}
                  </span>
                </th>
                {ACCESS_LEVELS.map((level) => {
                  const options = getLevelOptions(module, level);
                  if (options.length === 0) {
                    return (
                      <td key={level} className={`${CELL} text-muted-foreground`}>
                        <span aria-hidden>—</span>
                        <span className="sr-only">Not available</span>
                      </td>
                    );
                  }
                  const codes = options.map(({ code }) => code);
                  const givable = options.filter((option) => option.can_give);
                  const count = codes.filter((code) => selected.has(code)).length;
                  // Ticked when there is nothing left to give. Partly ticked roles can come from the API.
                  const isChecked =
                    count > 0 && (count === codes.length || givable.every(({ code }) => selected.has(code)));
                  return (
                    <td key={level} className={CELL}>
                      <Checkbox
                        className="mx-auto"
                        aria-label={`${LEVEL_LABELS[level]} ${module.name}`}
                        checked={isChecked}
                        indeterminate={!isChecked && count > 0}
                        disabled={!onChange || givable.length === 0}
                        onCheckedChange={(isOn) => onChange?.(setPermissions(value, codes, isOn, module))}
                      />
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
