import { OPENING_STEPS, type OpeningStep } from '@/lib/openingPath';

import { getActivePositions } from './schema';
import { CAMPAIGN_STEPS, type CampaignStep, type SetupStep } from './searchParams';
import type { ApprovalPart, EditableCampaign, PositionSetup } from './types';

export const CAMPAIGN_LABELS: Record<CampaignStep, string> = {
  details: 'Details and positions',
  rules: 'Who can apply',
  checks: 'Fair-play checks',
  reviewers: 'Reviewers',
  publish: 'Review and publish',
};
export const OPENING_LABELS: Record<OpeningStep, string> = {
  details: 'Details',
  skills: 'Skills',
  rounds: 'Rounds',
  questions: 'Questions and tasks',
  review: 'Final review',
};

const isOpeningStep = (step: SetupStep): step is OpeningStep => (OPENING_STEPS as readonly SetupStep[]).includes(step);
const isCampaignStep = (step: SetupStep): step is CampaignStep =>
  (CAMPAIGN_STEPS as readonly SetupStep[]).includes(step);

/** What belongs to an opening is only shown in a campaign, among the positions of its first step. */
export const toCampaignStep = (step: SetupStep): CampaignStep => (isCampaignStep(step) ? step : 'details');
export const toOpeningStep = (step: SetupStep): OpeningStep => (isOpeningStep(step) ? step : 'details');

/** After closing, only the people who rate can still change. */
export const getCampaignSteps = ({ status }: EditableCampaign): readonly CampaignStep[] =>
  status === 'closed' ? ['reviewers'] : CAMPAIGN_STEPS;

// The backend remembers a screen from 0 to 4, to open a draft again where it was left.
export const getBookmark = (step: CampaignStep) => CAMPAIGN_STEPS.indexOf(step);
export const readBookmark = (setupStep: number): CampaignStep => CAMPAIGN_STEPS.at(setupStep) ?? 'details';

export const getPositionSetup = (campaign: EditableCampaign, positionId: string) =>
  campaign.setup.jobs.find(({ job_id }) => job_id === positionId);

/** Finalised, or someone joined. */
export const isReadOnly = (setup: PositionSetup) => setup.is_locked || !!setup.finalised_at;

/** The parts that publishing needs, and whether each is ready. */
export const getCampaignDone = (campaign: EditableCampaign) =>
  ({
    details:
      campaign.name.trim().length >= 2 &&
      !!campaign.opens_on &&
      !!campaign.closes_on &&
      getActivePositions(campaign).length > 0,
    rules: !!campaign.setup.rules_approval,
  }) satisfies Partial<Record<CampaignStep, boolean>>;

/** The parts that a campaign needs from an opening. The campaign is the one that holds its setup. */
export function getOpeningDone(openingId: string | null, campaign: EditableCampaign | null) {
  const position = campaign?.jobs.find(({ job_id }) => job_id === openingId);
  const setup = campaign && openingId ? getPositionSetup(campaign, openingId) : undefined;
  const isApproved = (part: ApprovalPart) => !!setup?.approvals.some((approval) => approval.part === part);
  return {
    details: !!openingId,
    skills: isApproved('skills'),
    rounds: isApproved('steps'),
    questions: !!position?.steps.length && position.steps.every(({ approved_at }) => !!approved_at),
    review: !!setup?.finalised_at,
  } satisfies Record<OpeningStep, boolean>;
}
