import { parseAsString, parseAsStringLiteral } from 'nuqs/server';

import { STAGES } from '@/lib/candidateStage';
import { paginationSearchParams } from '@/lib/pagination';

export const candidateListSearchParams = {
  q: parseAsString.withDefault(''),
  stage: parseAsStringLiteral(['all', ...STAGES]).withDefault('all'),
  /** The ID of one position, from the Positions page. */
  job: parseAsString,
  ...paginationSearchParams,
};
