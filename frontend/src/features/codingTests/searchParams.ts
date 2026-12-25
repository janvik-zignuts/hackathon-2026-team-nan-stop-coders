import { parseAsString, parseAsStringLiteral, type inferParserType } from 'nuqs/server';

import { PROBLEM_LEVELS } from './types';

export const problemSearchParams = {
  q: parseAsString.withDefault(''),
  level: parseAsStringLiteral(['all', ...PROBLEM_LEVELS]).withDefault('all'),
};

export type ProblemFilters = inferParserType<typeof problemSearchParams>;

/** On a coding report: the problem that is open. */
export const codingReportSearchParams = { problem: parseAsString };
