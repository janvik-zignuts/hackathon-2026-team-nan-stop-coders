import { parseAsString, parseAsStringLiteral, type inferParserType } from 'nuqs/server';

import { CANDIDATE_STATUSES } from '@/lib/candidateStatus';

export const candidateSearchParams = {
  q: parseAsString.withDefault(''),
  status: parseAsStringLiteral(['all', ...CANDIDATE_STATUSES]).withDefault('all'),
};

export type CandidateFilters = inferParserType<typeof candidateSearchParams>;
