import { parseAsArrayOf, parseAsBoolean, parseAsString, parseAsStringLiteral, type inferParserType } from 'nuqs/server';

import { REPORT_ROUNDS } from './types';

export const REPORT_LIST_SHOWS = ['all', 'open', 'decided'] as const;

export const reportListSearchParams = {
  q: parseAsString.withDefault(''),
  show: parseAsStringLiteral(REPORT_LIST_SHOWS).withDefault('all'),
};
export type ReportListFilters = inferParserType<typeof reportListSearchParams>;

export const transcriptSearchParams = {
  q: parseAsString.withDefault(''),
  round: parseAsStringLiteral(['all', ...REPORT_ROUNDS]).withDefault('all'),
  /** Only answers used for scores. */
  scored: parseAsBoolean.withDefault(false),
};

/** `/compare?campaign=…&job_id=…&ids=a,b` */
export const compareSearchParams = {
  campaign: parseAsString.withDefault(''),
  job_id: parseAsString.withDefault(''),
  ids: parseAsArrayOf(parseAsString).withDefault([]),
};
