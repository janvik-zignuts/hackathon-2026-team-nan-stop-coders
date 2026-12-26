'use client';

import type { FieldValues, Path } from 'react-hook-form';

import { TextField } from '@/components/form/textField';

/** When a candidate can join the interview or the group discussion. The form needs the text fields `startsAt` and `endsAt`. */
export function WindowFields<T extends FieldValues & { startsAt: string; endsAt: string }>() {
  return (
    <div className="flex flex-col gap-4">
      <p>When can they join the call? Times are in your time zone.</p>
      <TextField<T> name={'startsAt' as Path<T>} type="datetime-local" label="Opens" required />
      <TextField<T> name={'endsAt' as Path<T>} type="datetime-local" label="Closes" required />
    </div>
  );
}
