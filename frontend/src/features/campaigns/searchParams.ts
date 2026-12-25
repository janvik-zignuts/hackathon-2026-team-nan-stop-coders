import { parseAsString, parseAsStringLiteral, type inferParserType } from 'nuqs/server';

import { CAMPAIGN_STATUSES } from './types';

export const STATUS_FILTERS = ['all', ...CAMPAIGN_STATUSES] as const;

export const campaignListSearchParams = {
  search: parseAsString.withDefault(''),
  status: parseAsStringLiteral(STATUS_FILTERS).withDefault('published'),
};
export type CampaignFilters = inferParserType<typeof campaignListSearchParams>;

export const SETUP_STEPS = [
  'details',
  'skills',
  'rounds',
  'questions',
  'review',
  'rules',
  'checks',
  'reviewers',
  'publish',
] as const;
export type SetupStep = (typeof SETUP_STEPS)[number];

/** `step` has no default: without one, the setup opens where it was left. */
export const setupSearchParams = {
  step: parseAsStringLiteral(SETUP_STEPS),
  position: parseAsString,
  /** On "Questions": the round that is open. */
  round: parseAsString,
};

export const CAMPAIGN_TABS = ['candidates', 'results'] as const;
export type CampaignTab = (typeof CAMPAIGN_TABS)[number];
export const campaignTabSearchParams = {
  tab: parseAsStringLiteral(CAMPAIGN_TABS).withOptions({ history: 'push' }),
};

/** The address of one part of the setup. */
export function getSetupPath(campaignId: string, step?: SetupStep, positionId?: string | null): string {
  const query = new URLSearchParams({ ...(step && { step }), ...(positionId && { position: positionId }) }).toString();
  return `/campaigns/${encodeURIComponent(campaignId)}/setup${query ? `?${query}` : ''}`;
}
