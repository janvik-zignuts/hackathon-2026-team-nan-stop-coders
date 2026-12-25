import { getActivePositions, hasPositionDetails } from './schema';
import { SETUP_STEPS, type SetupStep } from './searchParams';
import type { ApprovalPart, EditableCampaign, Position, PositionSetup } from './types';

export const SETUP_LABELS: Record<SetupStep, string> = {
  details: 'Details and positions',
  skills: 'Skills',
  rounds: 'Rounds',
  questions: 'Questions',
  review: 'Final review',
  rules: 'Who can apply',
  checks: 'Fair-play checks',
  reviewers: 'Reviewers',
  publish: 'Review and publish',
};

/** These are filled in for one position at a time. */
const POSITION_STEPS: readonly SetupStep[] = ['skills', 'rounds', 'questions', 'review'];
export const isPositionStep = (step: SetupStep) => POSITION_STEPS.includes(step);

/** After closing, only the people who rate can still change. */
export const getSetupSteps = ({ status }: EditableCampaign): readonly SetupStep[] =>
  status === 'closed' ? ['reviewers'] : SETUP_STEPS;

// The backend remembers one of its five screens, to open a draft again where it was left.
const BOOKMARKS: Record<SetupStep, number> = {
  details: 0,
  skills: 1,
  rounds: 2,
  questions: 3,
  review: 4,
  rules: 4,
  checks: 4,
  reviewers: 4,
  publish: 4,
};
export const getBookmark = (step: SetupStep) => BOOKMARKS[step];
export const readBookmark = (setupStep: number): SetupStep =>
  SETUP_STEPS.find((step) => BOOKMARKS[step] === setupStep) ?? 'details';

export const getPositionSetup = (campaign: EditableCampaign, positionId: string) =>
  campaign.setup.jobs.find(({ job_id }) => job_id === positionId);

export const getApproval = (campaign: EditableCampaign, positionId: string, part: ApprovalPart) =>
  getPositionSetup(campaign, positionId)?.approvals.find((approval) => approval.part === part);

/** Without an open application, so that its parts can still be drafted by AI. The same rule as the API. */
export const canAskAi = (campaign: EditableCampaign, position: Position, setup: PositionSetup) =>
  campaign.status !== 'closed' && !setup.is_locked && !setup.finalised_at && !isLive(campaign, position);

/** People can apply for it now, so it cannot be opened again. */
export const isLive = ({ status }: EditableCampaign, position: Position) =>
  status !== 'draft' && position.status === 'active';

/** Finalised, or someone applied. A live position that nobody applied for can still change. */
export const isReadOnly = (campaign: EditableCampaign, position: Position, setup: PositionSetup) =>
  setup.is_locked || (!!setup.finalised_at && !isLive(campaign, position));

/** The parts that publishing needs, and whether each is ready. Those of one position are for the chosen one. */
export function getDoneSteps(campaign: EditableCampaign, position: Position | undefined) {
  const positions = getActivePositions(campaign);
  const isApproved = (part: ApprovalPart) => !!position && !!getApproval(campaign, position.job_id, part);
  return {
    details:
      campaign.name.trim().length >= 2 &&
      !!campaign.opens_on &&
      !!campaign.closes_on &&
      positions.length > 0 &&
      positions.every(hasPositionDetails),
    skills: isApproved('skills'),
    rounds: isApproved('steps'),
    questions: !!position?.steps.length && position.steps.every(({ approved_at }) => !!approved_at),
    review: !!position && !!getPositionSetup(campaign, position.job_id)?.finalised_at,
    rules: !!campaign.setup.rules_approval,
  } satisfies Partial<Record<SetupStep, boolean>>;
}
