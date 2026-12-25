import { parseAsString, parseAsStringLiteral } from 'nuqs/server';

import { ORGANISATION_STATUSES } from './types';

/** Keys match the API's query parameters. */
export const organisationSearchParams = {
  search: parseAsString.withDefault(''),
  status: parseAsStringLiteral(ORGANISATION_STATUSES),
};
