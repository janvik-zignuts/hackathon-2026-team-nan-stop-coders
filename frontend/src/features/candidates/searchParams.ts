import { parseAsBoolean, parseAsString, parseAsStringLiteral, type inferParserType } from 'nuqs/server';

export const CANDIDATE_STAGE_FILTERS = ['all', 'interview', 'selected', 'rejected'] as const;

export const candidateSearchParams = {
  q: parseAsString.withDefault(''),
  stage: parseAsStringLiteral(CANDIDATE_STAGE_FILTERS).withDefault('all'),
  /** Set by "View candidates" of an opening. The search finds only names and emails. */
  job_id: parseAsString.withDefault(''),
  type: parseAsStringLiteral(['all', 'NORMAL', 'CAMPAIGN'] as const).withDefault('all'),
  sort: parseAsStringLiteral(['newest', 'name'] as const).withDefault('newest'),
  /** Also shows people who are shortlisted, rejected or withdrawn. */
  closed: parseAsBoolean.withDefault(false),
};

export type CandidateFilters = inferParserType<typeof candidateSearchParams>;
