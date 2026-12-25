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
