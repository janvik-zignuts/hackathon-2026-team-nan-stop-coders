import { parseAsString, parseAsStringLiteral } from 'nuqs/server';

export const RESULT_VIEWS = ['assessment', 'transcript', 'events', 'camera'] as const;

/** The report links to one interview with these. */
export const interviewResultsSearchParams = {
  /** The interview that is open. Without it, the latest one. */
  interview: parseAsString,
  results: parseAsStringLiteral(RESULT_VIEWS).withDefault('assessment'),
};
