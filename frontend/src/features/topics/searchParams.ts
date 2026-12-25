import { parseAsString, parseAsStringLiteral } from 'nuqs/server';

import { TOPIC_LEVELS, WORK_FIELDS } from './types';

/** Keys match the API's query parameters. */
export const topicSearchParams = {
  search: parseAsString.withDefault(''),
  field: parseAsStringLiteral(WORK_FIELDS),
  level: parseAsStringLiteral(TOPIC_LEVELS),
};
