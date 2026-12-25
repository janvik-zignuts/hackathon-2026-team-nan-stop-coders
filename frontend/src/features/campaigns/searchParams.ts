import { parseAsString, parseAsStringLiteral } from 'nuqs/server';

import { paginationSearchParams } from '@/lib/pagination';

import { CAMPAIGN_STATUSES, CANDIDATE_SOURCES, STAGES } from './types';

export const campaignListSearchParams = {
  status: parseAsStringLiteral(['all', ...CAMPAIGN_STATUSES]).withDefault('all'),
  q: parseAsString.withDefault(''),
  ...paginationSearchParams,
};

export const candidateListSearchParams = {
  q: parseAsString.withDefault(''),
  job: parseAsString.withDefault('all'),
  stage: parseAsStringLiteral(['all', ...STAGES]).withDefault('all'),
  source: parseAsStringLiteral(['all', ...CANDIDATE_SOURCES]).withDefault('all'),
  type: parseAsStringLiteral(['all', 'NORMAL', 'CAMPAIGN']).withDefault('all'),
  ...paginationSearchParams,
};

/** On "All candidates": whose candidates to show. */
export const campaignChoiceSearchParams = { campaign: parseAsString };

export const SETUP_STEPS = ['details', 'skills', 'questions', 'publish'] as const;
export type SetupStepName = (typeof SETUP_STEPS)[number];

export const setupSearchParams = {
  step: parseAsStringLiteral(SETUP_STEPS),
  job: parseAsString,
};
