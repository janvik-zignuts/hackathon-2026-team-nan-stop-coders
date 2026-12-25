import type { ComponentProps } from 'react';

import type { Badge } from '@/components/ui/badge';

import type { CampaignPerson, PersonType, RuleResult, Source, Stage, StepKind } from './types';

type BadgeLook = { label: string; variant: ComponentProps<typeof Badge>['variant'] };

export const STAGE_LABELS: Record<Stage, string> = {
  applied: 'Applied',
  test: 'Test',
  interview: 'Interview',
  selected: 'Shortlisted',
  rejected: 'Rejected',
};

export const STEP_LABELS: Record<StepKind, string> = { test: 'Test', interview: 'Interview' };

export const SOURCE_LABELS: Record<Source, string> = {
  HR_MANUAL: 'Added by hand',
  PUBLIC_LINK: 'Public link',
  CSV_IMPORT: 'Uploaded list',
  REFERRAL: 'Referral',
  LINKEDIN: 'LinkedIn',
  JOB_PORTAL: 'Job site',
  ATS_IMPORT: 'Another hiring system',
  OTHER: 'Other',
};

export const PERSON_TYPE_LABELS: Record<PersonType, string> = {
  NORMAL: 'Without a campaign',
  CAMPAIGN: 'In a campaign',
};

export const RULE_DISPLAY: Record<RuleResult, BadgeLook> = {
  met: { label: 'Fits', variant: 'success' },
  not_met: { label: 'Does not fit', variant: 'warning' },
  unknown: { label: 'Details missing', variant: 'secondary' },
};

const STAGE_VARIANTS: Record<Stage, BadgeLook['variant']> = {
  applied: 'secondary',
  test: 'secondary',
  interview: 'secondary',
  selected: 'sun',
  rejected: 'destructive',
};

export const countPeople = (count: number) => `${count.toLocaleString('en-IN')} ${count === 1 ? 'person' : 'people'}`;

export const isDecided = ({ stage }: Pick<CampaignPerson, 'stage'>) => stage === 'selected' || stage === 'rejected';

/** Nobody can decide about these people any more. */
export const isFinal = (person: Pick<CampaignPerson, 'stage' | 'withdrawn'>) => person.withdrawn || isDecided(person);

export function statusDisplay(person: Pick<CampaignPerson, 'stage' | 'on_hold' | 'withdrawn'>): BadgeLook {
  if (person.withdrawn) return { label: 'Data removed', variant: 'secondary' };
  if (person.on_hold && !isDecided(person)) {
    return { label: `On hold, ${STAGE_LABELS[person.stage].toLowerCase()}`, variant: 'warning' };
  }
  return { label: STAGE_LABELS[person.stage], variant: STAGE_VARIANTS[person.stage] };
}

export function scoreText({ marks_hidden, score }: Pick<CampaignPerson, 'marks_hidden' | 'score'>): string {
  if (marks_hidden) return 'Rate first, then see the AI scores';
  if (!score || score.status === 'not_started') return 'Not scored yet';
  return score.total === null ? 'Not complete yet' : `${score.total} of 100`;
}

export function matchText({
  resume_match_score,
  has_resume,
}: Pick<CampaignPerson, 'resume_match_score' | 'has_resume'>): string {
  if (resume_match_score !== null) return `${resume_match_score}%`;
  return has_resume ? 'Not ready' : 'No resume';
}

/** The step that "move to the next step" most likely opens. The server decides. */
export function likelyNextStep({ stage, score }: Pick<CampaignPerson, 'stage' | 'score'>): StepKind | undefined {
  const steps = score?.steps ?? [];
  const current = steps.findIndex(({ kind }) => kind === stage);
  return steps[current + 1]?.kind;
}
