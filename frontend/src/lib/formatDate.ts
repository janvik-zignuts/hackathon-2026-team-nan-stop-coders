import { format, isToday, isYesterday } from 'date-fns';

/** "25 Dec 2026" */
export const formatDay = (iso: string) => format(new Date(iso), 'd MMM yyyy');

/** "Today, 11:20", "Yesterday, 16:05" or "23 Dec, 14:40" */
export function formatRecent(iso: string): string {
  const date = new Date(iso);
  if (isToday(date)) return format(date, "'Today,' HH:mm");
  if (isYesterday(date)) return format(date, "'Yesterday,' HH:mm");
  return format(date, 'd MMM, HH:mm');
}

/** "25 Dec 2026, 14:40", on the reader's clock, or in `timeZone` with its name added. */
export function formatDateTime(iso: string, timeZone?: string | null): string {
  const options = { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' } as const;
  try {
    return new Intl.DateTimeFormat('en-GB', {
      ...options,
      ...(timeZone && { timeZone, timeZoneName: 'short' }),
    }).format(new Date(iso));
  } catch {
    // A time zone this browser does not know.
    return new Intl.DateTimeFormat('en-GB', options).format(new Date(iso));
  }
}
