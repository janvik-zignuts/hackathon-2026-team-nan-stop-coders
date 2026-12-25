import { parseAsString, parseAsStringLiteral, type inferParserType } from 'nuqs/server';

export const JOB_STATUS_FILTERS = ['all', 'draft', 'active', 'closed'] as const;

export const jobSearchParams = {
  search: parseAsString.withDefault(''),
  status: parseAsStringLiteral(JOB_STATUS_FILTERS).withDefault('active'),
};

export type JobFilters = inferParserType<typeof jobSearchParams>;

/** On the job form: the opening to edit. */
export const jobFormSearchParams = { id: parseAsString };
