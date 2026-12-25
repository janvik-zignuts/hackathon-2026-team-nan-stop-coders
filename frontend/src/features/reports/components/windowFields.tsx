'use client';

import { TextField } from '@/components/form/textField';

import { getTimeZone, type WindowFields as WindowValues } from '../schema';

/** Use inside a form that has `starts_at` and `ends_at`. */
export function WindowFields() {
  return (
    <div className="flex flex-col gap-2">
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField<WindowValues> name="starts_at" label="Can join from" type="datetime-local" required />
        <TextField<WindowValues> name="ends_at" label="Until" type="datetime-local" required />
      </div>
      <p className="text-muted-foreground">
        The candidate can join at any moment between the two. Times are in {getTimeZone().replaceAll('_', ' ')}.
      </p>
    </div>
  );
}
