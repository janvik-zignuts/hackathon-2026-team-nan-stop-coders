import { isValid, parseISO } from 'date-fns';
import { createParser, parseAsString, type inferParserType } from 'nuqs/server';

/** The days the date fields accept. A half-typed year such as 0202 is outside it. */
export const FIRST_DAY = '2000-01-01';
export const LAST_DAY = '2099-12-31';

/** A real calendar day, "2026-12-25", within the accepted range. */
export const isDay = (value: string) =>
  /^\d{4}-\d{2}-\d{2}$/.test(value) && value >= FIRST_DAY && value <= LAST_DAY && isValid(parseISO(value));

const parseAsDay = createParser({ parse: (value) => (isDay(value) ? value : null), serialize: String });

/** Keys match the query parameters of the `/analytics` endpoints. */
export const analyticsSearchParams = { job_id: parseAsString, from: parseAsDay, to: parseAsDay };

export type AnalyticsFilters = inferParserType<typeof analyticsSearchParams>;

/** The API refuses a start after the end. The date that was not just changed gives way. */
export function changeFilters(filters: AnalyticsFilters, patch: Partial<AnalyticsFilters>): AnalyticsFilters {
  const next = { ...filters, ...patch };
  if (!next.from || !next.to || next.from <= next.to) return next;
  return patch.to ? { ...next, from: null } : { ...next, to: null };
}
