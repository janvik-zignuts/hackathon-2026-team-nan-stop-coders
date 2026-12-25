import { parseAsString, parseAsStringLiteral } from 'nuqs/server';

import { ORGANISATION_STATUSES } from './types';

/** Keys match the API's query parameters. */
export const organisationSearchParams = {
  search: parseAsString.withDefault(''),
  status: parseAsStringLiteral(ORGANISATION_STATUSES),
};

export type OrganisationTab = 'overview' | 'members' | 'modules' | 'credits' | 'history';

/** The tabs that are offered. Modules is built but hidden: add `'modules'` here to bring it back. */
export const ORGANISATION_TABS = [
  'overview',
  'members',
  'credits',
  'history',
] as const satisfies readonly OrganisationTab[];

/** The open section of the details page. Back returns to the previous one. */
export const organisationDetailSearchParams = {
  tab: parseAsStringLiteral(ORGANISATION_TABS).withDefault('overview').withOptions({ history: 'push' }),
};
