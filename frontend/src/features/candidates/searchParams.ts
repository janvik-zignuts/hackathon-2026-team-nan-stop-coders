import { parseAsBoolean, parseAsString, parseAsStringLiteral, type inferParserType } from 'nuqs/server';

import { STAGES } from '@/lib/candidateStage';

export const CANDIDATE_STAGE_FILTERS = ['all', ...STAGES] as const;

export const candidateSearchParams = {
  q: parseAsString.withDefault(''),
  stage: parseAsStringLiteral(CANDIDATE_STAGE_FILTERS).withDefault('all'),
  /** Set by "View candidates" of an opening. The search finds only names and emails. */
  job_id: parseAsString.withDefault(''),
  type: parseAsStringLiteral(['all', 'NORMAL', 'CAMPAIGN'] as const).withDefault('all'),
  sort: parseAsStringLiteral(['newest', 'name'] as const).withDefault('newest'),
  /** Also shows people who are selected, rejected or withdrawn. */
  closed: parseAsBoolean.withDefault(false),
};

export type CandidateFilters = inferParserType<typeof candidateSearchParams>;
