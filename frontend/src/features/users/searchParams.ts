import { parseAsStringLiteral } from 'nuqs/server';

import { INVITE_STATUSES } from './types';

export const TEAM_TABS = ['members', 'invites', 'roles'] as const;
export type TeamTab = (typeof TEAM_TABS)[number];

export const teamSearchParams = {
  tab: parseAsStringLiteral(TEAM_TABS).withDefault('members').withOptions({ history: 'push' }),
  /** Filters the invites. Matches the API's `status`. */
  status: parseAsStringLiteral(INVITE_STATUSES),
};
