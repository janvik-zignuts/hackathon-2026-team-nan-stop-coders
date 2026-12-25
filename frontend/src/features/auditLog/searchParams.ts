import { parseAsString } from 'nuqs/server';

/** Keys match the API's query parameters. */
export const auditSearchParams = {
  organisation_id: parseAsString,
  /** The start of an action, such as "payment." */
  action: parseAsString,
  actor_id: parseAsString,
  entity_id: parseAsString,
};
