'use client';

import { BriefcaseBusinessIcon } from 'lucide-react';
import { useQueryStates } from 'nuqs';
import { useEffect, useMemo, useRef, useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { ConfirmDialog } from '@/components/confirmDialog';
import { EmptyState } from '@/components/emptyState';
import { PageHeader } from '@/components/pageHeader';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';

import { useCampaign } from '../../api/hooks/useCampaign';
import { useUpdateCampaign } from '../../api/hooks/useUpdateCampaign';
import { getName, STATUS_DISPLAY } from '../../display';
import { setupSearchParams, type SetupStep } from '../../searchParams';
import {
  getBookmark,
  getDoneSteps,
  getPositionSetup,
  getSetupSteps,
  isPositionStep,
  isReadOnly,
  readBookmark,
} from '../../setupSteps';
import type { EditableCampaign, Position } from '../../types';
import { CampaignNotFound, isMissingCampaign } from '../campaignNotFound';
import { CampaignSetupSkeleton } from './campaignSetupSkeleton';
import { ChecksStep } from './checksStep';
import { DetailsStep } from './detailsStep';
import { PositionPicker } from './positionPicker';
import { PublishStep } from './publishStep';
import { ReadOnlyNotice } from './positionParts';
import { ReviewStep } from './reviewStep';
import { RoundsContentStep } from './roundsContentStep';
import { RoundsStep } from './roundsStep';
import { ReviewersStep } from './reviewersStep';
import { RulesStep } from './rulesStep';
import { SetupContext, type SetupNavigation, type SetupSlots } from './setupContext';
import { SetupMenu } from './setupMenu';
import { SkillsStep } from './skillsStep';

export function CampaignSetupSection({ campaignId, ...slots }: { campaignId: string } & SetupSlots) {
  const { data, error, refetch } = useCampaign(campaignId);

  if (!data && isMissingCampaign(error)) return <CampaignNotFound />;
  return (
    <AsyncContent
      data={data}
      error={error}
      onRetry={() => void refetch()}
      loadingLabel="Loading the campaign setup…"
      skeleton={<CampaignSetupSkeleton />}
    >
      {({ setup, ...campaign }) =>
        setup ? (
          <Setup campaign={{ ...campaign, setup }} slots={slots} />
        ) : (
          <EmptyState title="You cannot change this campaign" description="Ask an admin of your organisation." />
        )
      }
    </AsyncContent>
  );
}

type Target = { step: SetupStep; position: string | null; round?: string };

function Setup({ campaign, slots }: { campaign: EditableCampaign; slots: SetupSlots }) {
  const [params, setParams] = useQueryStates(setupSearchParams);
  const bookmark = useUpdateCampaign(campaign.id);
  const hasUnsavedChanges = useRef(false);
  const hasMoved = useRef(false);
  const [blocked, setBlocked] = useState<Target | null>(null);

  const steps = getSetupSteps(campaign);
  const wanted = params.step ?? readBookmark(campaign.setup.setup_step);
  const step = steps.includes(wanted) ? wanted : steps[0];
  const position = campaign.jobs.find(({ job_id }) => job_id === params.position) ?? campaign.jobs.at(0);

  // Tells keyboard and screen reader users that the step changed.
  useEffect(() => {
    if (!hasMoved.current) return;
    hasMoved.current = false;
    const title = document.getElementById('setup-step-title');
    title?.focus({ preventScroll: true });
    title?.scrollIntoView({ block: 'center' });
  }, [step, position?.job_id]);

  const move = (target: Target) => {
    hasUnsavedChanges.current = false;
    hasMoved.current = true;
    void setParams({ ...target, round: target.round ?? null }, { history: 'push' });
    // Only a bookmark: when it cannot be saved, nothing is lost and nobody needs to know.
    const setupStep = getBookmark(target.step);
    if (campaign.status === 'draft' && setupStep > campaign.setup.setup_step)
      bookmark.mutate({ setup_step: setupStep });
  };

  const goTo: SetupNavigation['goTo'] = (nextStep, positionId, round) => {
    const target = { step: nextStep, position: positionId ?? position?.job_id ?? null, round };
    if (hasUnsavedChanges.current) setBlocked(target);
    else move(target);
  };

  const current = position?.job_id ?? null;
  const goNext = (round?: string) => {
    if (round) return move({ step, position: current, round });
    // After the final review of one position comes the next one that is not finalised.
    const next = campaign.jobs.find(
      (job) => job.status === 'active' && job !== position && !getPositionSetup(campaign, job.job_id)?.finalised_at,
    );
    if (step === 'review' && next) return move({ step: 'skills', position: next.job_id });
    const following = steps.at(steps.indexOf(step) + 1);
    if (following) move({ step: following, position: current });
  };

  const navigation: SetupNavigation = {
    slots,
    goTo,
    goNext,
    goBack: () => goTo(steps[Math.max(0, steps.indexOf(step) - 1)]),
    isFirst: step === steps[0],
    // Stable, because the forms use it in an effect.
    setHasUnsavedChanges: useMemo(() => (hasChanges: boolean) => void (hasUnsavedChanges.current = hasChanges), []),
  };

  const { label, badge } = STATUS_DISPLAY[campaign.status];

  return (
    <SetupContext value={navigation}>
      <PageHeader
        title={
          <>
            {getName(campaign)}{' '}
            <Badge variant={badge} className="align-middle tracking-normal">
              {label}
            </Badge>
          </>
        }
        description={
          campaign.status === 'draft'
            ? 'Go through the steps one by one. You can leave and come back at any time.'
            : campaign.status === 'closed'
              ? 'This campaign is closed. Only its reviewers can still change.'
              : 'People can already apply. A change counts from now on.'
        }
      />
      <div className="@container/setup">
        <div className="grid items-start gap-8 @4xl/setup:grid-cols-[16rem_minmax(0,1fr)]">
          {steps.length > 1 && (
            <SetupMenu
              steps={steps}
              current={step}
              done={getDoneSteps(campaign, position)}
              onSelect={(next) => goTo(next)}
            />
          )}
          <div
            key={`${step}-${isPositionStep(step) ? position?.job_id : ''}`}
            className="flex min-w-0 animate-in flex-col gap-6 duration-200 fade-in motion-reduce:animate-none"
          >
            {step === 'details' && <DetailsStep campaign={campaign} />}
            {step === 'rules' && <RulesStep campaign={campaign} />}
            {isPositionStep(step) &&
              (position ? (
                <PositionStep
                  campaign={campaign}
                  position={position}
                  step={step}
                  onSelectPosition={(positionId) => goTo(step, positionId)}
                />
              ) : (
                <EmptyState
                  icon={<BriefcaseBusinessIcon />}
                  title="Add a position first"
                  description="Skills, rounds and questions belong to a position."
                  actions={
                    <Button type="button" onClick={() => goTo('details')}>
                      Add a position
                    </Button>
                  }
                />
              ))}
            {step === 'checks' && <ChecksStep campaign={campaign} position={position} />}
            {step === 'reviewers' && <ReviewersStep campaign={campaign} />}
            {step === 'publish' && <PublishStep campaign={campaign} />}
          </div>
        </div>
      </div>

      <ConfirmDialog
        open={blocked !== null}
        onOpenChange={(open) => !open && setBlocked(null)}
        title="Leave without saving?"
        description="What you changed in this step is not saved yet."
        confirmLabel="Leave without saving"
        cancelLabel="Stay here"
        onConfirm={() => {
          if (blocked) move(blocked);
          setBlocked(null);
        }}
      />
    </SetupContext>
  );
}

type PositionStepProps = {
  campaign: EditableCampaign;
  position: Position;
  step: SetupStep;
  onSelectPosition: (positionId: string) => void;
};

/** One step for one position, with the choice of the position above it. */
function PositionStep({ campaign, position, step, onSelectPosition }: PositionStepProps) {
  const setup = getPositionSetup(campaign, position.job_id);
  if (!setup) return null;
  const parts = { campaign, position, setup, isReadOnly: isReadOnly(campaign, position, setup) };
  return (
    <>
      <PositionPicker positions={campaign.jobs} value={position.job_id} onSelect={onSelectPosition} />
      {parts.isReadOnly && <ReadOnlyNotice campaign={campaign} position={position} setup={setup} />}
      {step === 'skills' && <SkillsStep {...parts} />}
      {step === 'rounds' && <RoundsStep {...parts} />}
      {step === 'questions' && <RoundsContentStep {...parts} />}
      {step === 'review' && <ReviewStep {...parts} />}
    </>
  );
}
