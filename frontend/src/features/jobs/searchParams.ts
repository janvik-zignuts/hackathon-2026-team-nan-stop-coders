import { parseAsString, parseAsStringLiteral } from 'nuqs/server';

import { JOB_FIELDS } from './types';

export const jobSearchParams = {
  field: parseAsStringLiteral(['all', ...JOB_FIELDS]).withDefault('all'),
};

/** On the job form: the draft to continue. */
export const jobFormSearchParams = { draft: parseAsString };
