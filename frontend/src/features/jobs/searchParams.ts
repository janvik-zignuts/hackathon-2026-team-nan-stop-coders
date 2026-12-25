import { parseAsString, parseAsStringLiteral } from 'nuqs/server';

import { paginationSearchParams } from '@/lib/pagination';

import { JOB_STATUSES } from './types';

export const jobListSearchParams = {
  status: parseAsStringLiteral(['all', ...JOB_STATUSES]).withDefault('all'),
  ...paginationSearchParams,
};

/** On the job form: the draft to continue. */
export const jobFormSearchParams = { draft: parseAsString };
