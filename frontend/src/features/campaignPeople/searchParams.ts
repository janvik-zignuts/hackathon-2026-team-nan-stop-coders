import { createParser, parseAsBoolean, parseAsString, parseAsStringLiteral, type inferParserType } from 'nuqs/server';

import { CANDIDATE_SOURCES, STAGES } from '@/lib/candidateStage';

import { PERSON_TYPES, RULE_RESULTS } from './types';

export const peopleSearchParams = {
  view: parseAsStringLiteral(['list', 'board'] as const).withDefault('list'),
  search: parseAsString.withDefault(''),
  job_id: parseAsString.withDefault(''),
  stage: parseAsStringLiteral(STAGES),
  rule_result: parseAsStringLiteral(RULE_RESULTS),
  source: parseAsStringLiteral(CANDIDATE_SOURCES),
  candidate_type: parseAsStringLiteral(PERSON_TYPES),
  candidate_source: parseAsStringLiteral(CANDIDATE_SOURCES),
  on_hold: parseAsBoolean,
  needs_action: parseAsBoolean,
  include_withdrawn: parseAsBoolean.withDefault(false),
  sort: parseAsStringLiteral(['newest', 'score'] as const).withDefault('newest'),
};

export type PeopleFilters = inferParserType<typeof peopleSearchParams>;

const DAY = /^(19|20)\d{2}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$/;
/** While a year is being typed, the browser already gives days such as "0002-12-25". */
export const isDay = (value: string) => DAY.test(value) && !Number.isNaN(Date.parse(value));

const parseAsDay = createParser({ parse: (value) => (isDay(value) ? value : null), serialize: String });

export const resultsSearchParams = {
  from: parseAsDay.withDefault(''),
  to: parseAsDay.withDefault(''),
  job_id: parseAsString.withDefault(''),
};

export type ResultsFilters = inferParserType<typeof resultsSearchParams>;
