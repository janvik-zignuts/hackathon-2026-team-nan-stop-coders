import { parseAsString, parseAsStringLiteral, type inferParserType } from 'nuqs/server';

export const CANDIDATE_STAGE_FILTERS = ['all', 'applied', 'test', 'interview', 'selected', 'rejected'] as const;

export const candidateSearchParams = {
  q: parseAsString.withDefault(''),
  stage: parseAsStringLiteral(CANDIDATE_STAGE_FILTERS).withDefault('all'),
};

export type CandidateFilters = inferParserType<typeof candidateSearchParams>;
