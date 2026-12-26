import { parseAsString, parseAsStringLiteral, type inferParserType } from 'nuqs/server';

import { OPENING_STEPS, type OpeningStep } from '@/lib/openingPath';

import { CAMPAIGN_STATUSES } from './types';

export const STATUS_FILTERS = ['all', ...CAMPAIGN_STATUSES] as const;

export const campaignListSearchParams = {
  search: parseAsString.withDefault(''),
  status: parseAsStringLiteral(STATUS_FILTERS).withDefault('published'),
};
export type CampaignFilters = inferParserType<typeof campaignListSearchParams>;

export const CAMPAIGN_STEPS = ['details', 'rules', 'checks', 'reviewers', 'publish'] as const;
export type CampaignStep = (typeof CAMPAIGN_STEPS)[number];
/** A step of a campaign or of an opening. */
export type SetupStep = CampaignStep | OpeningStep;

/** `step` has no default: without one, the setup opens where it was left. */
export const setupSearchParams = {
  step: parseAsStringLiteral(CAMPAIGN_STEPS),
  /** On "Fair-play checks": whose notice is shown. */
  position: parseAsString,
};

/** For preparing an opening. Without an `id` it is a new one. */
export const openingSearchParams = {
  id: parseAsString,
  step: parseAsStringLiteral(OPENING_STEPS).withDefault('details'),
  /** On "Questions and tasks": the round that is open. */
  round: parseAsString,
};

export const CAMPAIGN_TABS = ['candidates', 'results'] as const;
export type CampaignTab = (typeof CAMPAIGN_TABS)[number];
export const campaignTabSearchParams = {
  tab: parseAsStringLiteral(CAMPAIGN_TABS).withOptions({ history: 'push' }),
};

/** The address of one part of the setup. */
export function getSetupPath(campaignId: string, step?: CampaignStep): string {
  return `/campaigns/${encodeURIComponent(campaignId)}/setup${step ? `?${new URLSearchParams({ step })}` : ''}`;
}
