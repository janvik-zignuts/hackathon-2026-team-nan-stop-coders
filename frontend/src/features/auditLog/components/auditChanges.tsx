import type { ReactNode } from 'react';

import { entityLabel } from '../labels';

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && !Array.isArray(value);

const isSimple = (value: unknown) => typeof value !== 'object' || value === null;

/** The values are free JSON from the API, so they are only ever rendered as text. */
function Value({ value }: { value: unknown }): ReactNode {
  if (value === undefined || value === null || value === '' || (Array.isArray(value) && !value.length)) {
    return <span className="text-muted-foreground">Empty</span>;
  }
  if (typeof value === 'boolean') return value ? 'Yes' : 'No';
  if (typeof value !== 'object') return String(value);
  if (Array.isArray(value) && value.every(isSimple)) return value.map(String).join(', ');
  return <pre className="font-mono text-sm whitespace-pre-wrap">{JSON.stringify(value, null, 2)}</pre>;
}

/** Old and new values side by side, one block for each field. */
export function AuditChanges({ before, after }: { before: unknown; after: unknown }) {
  const hasBefore = before !== null && before !== undefined;
  const hasAfter = after !== null && after !== undefined;
  if (!hasBefore && !hasAfter) return <p className="text-muted-foreground">No values were recorded.</p>;

  // Anything that is not an object with named fields is shown whole.
  const isByField = (!hasBefore || isRecord(before)) && (!hasAfter || isRecord(after));
  const oldValues = isRecord(before) ? before : {};
  const newValues = isRecord(after) ? after : {};
  const fields = isByField
    ? [...new Set([...Object.keys(oldValues), ...Object.keys(newValues)])].map((key) => ({
        key,
        name: entityLabel(key),
        before: oldValues[key],
        after: newValues[key],
      }))
    : [{ key: 'value', name: 'Value', before, after }];

  if (!fields.length) return <p className="text-muted-foreground">No values were recorded.</p>;

  return (
    <ul className="flex flex-col gap-3">
      {fields.map((field) => (
        <li key={field.key} className="space-y-2 rounded-lg border p-3">
          <p className="font-bold wrap-break-word">{field.name}</p>
          <dl className="grid gap-2 sm:grid-cols-2">
            {hasBefore && (
              <div className="min-w-0 rounded-md bg-muted p-2.5 wrap-anywhere">
                <dt className="text-sm text-muted-foreground">Before</dt>
                <dd>
                  <Value value={field.before} />
                </dd>
              </div>
            )}
            {hasAfter && (
              <div className="min-w-0 rounded-md bg-secondary p-2.5 wrap-anywhere">
                <dt className="text-sm text-muted-foreground">After</dt>
                <dd>
                  <Value value={field.after} />
                </dd>
              </div>
            )}
          </dl>
        </li>
      ))}
    </ul>
  );
}
