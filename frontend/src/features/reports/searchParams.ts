import { parseAsBoolean, parseAsString, parseAsStringLiteral } from 'nuqs/server';

import { REPORT_ROUNDS } from './types';

export const transcriptSearchParams = {
  q: parseAsString.withDefault(''),
  round: parseAsStringLiteral(['all', ...REPORT_ROUNDS]).withDefault('all'),
  /** Only answers used for scores. */
  scored: parseAsBoolean.withDefault(false),
};
