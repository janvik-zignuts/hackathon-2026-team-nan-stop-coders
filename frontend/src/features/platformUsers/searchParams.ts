import { parseAsString, parseAsStringLiteral } from 'nuqs/server';

import { USER_STATUSES } from './types';

/** Keys match the API's query parameters. `user` is the account whose details are open. */
export const platformUserSearchParams = {
  search: parseAsString.withDefault(''),
  status: parseAsStringLiteral(USER_STATUSES),
  organisation_id: parseAsString,
  user: parseAsString,
};
