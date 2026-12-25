import { addDays, format, startOfHour, addHours } from 'date-fns';

import type { WindowFields } from './schema';
import type { Report } from './types';

/** The value of a `datetime-local` field, in the time zone of this computer. */
const toField = (date: Date) => format(date, "yyyy-MM-dd'T'HH:mm");

/** The saved time while it can still be used. Otherwise three days, starting with the next full hour. */
export function toDefaultWindow(saved: Report['window']): WindowFields {
  if (saved && !saved.missed && new Date(saved.ends_at) > new Date()) {
    return { starts_at: toField(new Date(saved.starts_at)), ends_at: toField(new Date(saved.ends_at)) };
  }
  const start = addHours(startOfHour(new Date()), 1);
  return { starts_at: toField(start), ends_at: toField(addDays(start, 3)) };
}
