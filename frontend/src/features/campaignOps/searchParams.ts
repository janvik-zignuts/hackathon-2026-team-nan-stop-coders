import { parseAsBoolean, parseAsString, parseAsStringLiteral } from 'nuqs/server';

import { CANDIDATE_SOURCES, STAGES } from '@/lib/candidateStage';
import { paginationSearchParams } from '@/lib/pagination';

import { CAMPAIGN_STATUSES, MESSAGE_STATUSES } from './types';

export const campaignListSearchParams = {
  status: parseAsStringLiteral(['all', ...CAMPAIGN_STATUSES]).withDefault('published'),
  q: parseAsString.withDefault(''),
  ...paginationSearchParams,
};

export const candidateListSearchParams = {
  q: parseAsString.withDefault(''),
  job: parseAsString.withDefault('all'),
  stage: parseAsStringLiteral(['all', ...STAGES]).withDefault('all'),
  source: parseAsStringLiteral(['all', ...CANDIDATE_SOURCES]).withDefault('all'),
  type: parseAsStringLiteral(['all', 'NORMAL', 'CAMPAIGN']).withDefault('all'),
  sort: parseAsStringLiteral(['newest', 'score']).withDefault('newest'),
  /** Only people who need the reader to do something. */
  todo: parseAsBoolean.withDefault(false),
  view: parseAsStringLiteral(['list', 'board']).withDefault('list'),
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

export const messageListSearchParams = {
  status: parseAsStringLiteral(['all', ...MESSAGE_STATUSES]).withDefault('all'),
  ...paginationSearchParams,
};

export const deletionListSearchParams = {
  status: parseAsStringLiteral(['asked', 'done']).withDefault('asked'),
  ...paginationSearchParams,
};
