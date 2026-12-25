'use client';

import { ListChecksIcon } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useQueryStates } from 'nuqs';
import type { ReactNode } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { PageHeader } from '@/components/pageHeader';
import { PanelSkeleton } from '@/components/skeletons';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';
import { OPENING_STEPS, type OpeningStep } from '@/lib/openingPath';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useCampaign } from '../../api/hooks/useCampaign';
import { useOpeningSetup, useStartOpeningSetup } from '../../api/hooks/useOpeningSetup';
import { useSavedPosition } from '../../api/hooks/useSavedPosition';
import { count, getErrorText, getTitle } from '../../display';
import { openingSearchParams } from '../../searchParams';
import { getOpeningDone, getPositionSetup, isReadOnly, OPENING_LABELS, toOpeningStep } from '../../setupSteps';
import type { EditableCampaign, JobStatus } from '../../types';
import { ReadOnlyNotice } from './positionParts';
import { ReviewStep } from './reviewStep';
import { RoundsContentStep } from './roundsContentStep';
import { RoundsStep } from './roundsStep';
import { useSetupNavigation, type SetupSlots } from './setupContext';
import { SetupFrame } from './setupFrame';
import { ProblemNotice, StepIntro } from './setupParts';
import { SkillsStep } from './skillsStep';

type SavedOpening = { id: string; status: JobStatus };

type DetailsSlotProps = {
  /** Null for a new opening. */
  openingId: string | null;
  onSaved: (opening: SavedOpening) => Promise<void>;
  onDirtyChange: (isDirty: boolean) => void;
};

type OpeningSetupSectionProps = SetupSlots & {
  /** The form with the details, which belongs to another feature. */
  renderDetails: (props: DetailsSlotProps) => ReactNode;
};

/**
 * Creates and prepares an opening: details, skills, rounds, questions and the final review. The API keeps
 * everything but the details in a campaign that no list shows, so these steps work with the ID of that one.
 */
export function OpeningSetupSection({ renderDetails, ...slots }: OpeningSetupSectionProps) {
  const router = useRouter();
  const [{ id, step }, setParams] = useQueryStates(openingSearchParams);
  const setup = useOpeningSetup(id);
  const campaignId = setup.data?.campaign_id ?? null;
  const { data, error, refetch } = useCampaign(campaignId);
  const campaign: EditableCampaign | null = data?.setup ? { ...data, setup: data.setup } : null;
  // A new opening has only its details until they are saved.
  const current = id ? step : 'details';

  return (
    <>
      {id ? <OpeningHeader openingId={id} isReady={setup.data?.is_ready} /> : <NewOpeningHeader />}
      <SetupFrame
        slots={slots}
        steps={OPENING_STEPS}
        labels={OPENING_LABELS}
        current={current}
        done={getOpeningDone(id, campaign)}
        isStarting={!id}
        toStep={toOpeningStep}
        onMove={({ step: next, round }) => void setParams({ step: next, round: round ?? null }, { history: 'push' })}
        onFinish={() => router.push('/openings')}
      >
        {current === 'details' || !id ? (
          <DetailsStep
            openingId={id}
            hasSetup={!!campaignId}
            render={renderDetails}
            onCreated={(newId) => void setParams({ id: newId })}
          />
        ) : (
          <AsyncContent
            data={setup.data}
            error={setup.error && { message: getErrorText(setup.error) }}
            onRetry={() => void setup.refetch()}
            loadingLabel="Loading the opening…"
            skeleton={<PanelSkeleton rows={5} />}
          >
            {({ campaign_id, waiting_count }) =>
              campaign_id ? (
                <AsyncContent
                  data={data}
                  error={error}
                  onRetry={() => void refetch()}
                  loadingLabel="Loading the opening…"
                  skeleton={<PanelSkeleton rows={5} />}
                >
                  {() => (
                    <PreparedStep openingId={id} campaign={campaign} step={current} waitingCount={waiting_count} />
                  )}
                </AsyncContent>
              ) : (
                <StartSetup openingId={id} />
              )
            }
          </AsyncContent>
        )}
      </SetupFrame>
    </>
  );
}

function NewOpeningHeader() {
  return (
    <PageHeader
      title="Create an opening"
      description="Describe the opening, then prepare its skills, rounds and questions. After that, campaigns can use it."
    />
  );
}

function OpeningHeader({ openingId, isReady }: { openingId: string; isReady: boolean | undefined }) {
  const { data } = useSavedPosition(openingId);
  return (
    <PageHeader
      title={
        <>
          <span className="wrap-anywhere">{data ? getTitle(data) : 'Edit opening'}</span>{' '}
          {isReady !== undefined && (
            <Badge variant={isReady ? 'success' : 'warning'} className="align-middle tracking-normal">
              {isReady ? 'Ready' : 'Not ready'}
            </Badge>
          )}
        </>
      }
      description={
        isReady
          ? 'Campaigns can use this opening. Each one gets its own copy of the skills, rounds and questions.'
          : 'Go through the steps one by one. You can leave and come back at any time.'
      }
    />
  );
}

type PreparedStepProps = {
  openingId: string;
  /** Null for people who may not change it. */
  campaign: EditableCampaign | null;
  step: Exclude<OpeningStep, 'details'>;
  waitingCount: number;
};

function PreparedStep({ openingId, campaign, step, waitingCount }: PreparedStepProps) {
  const position = campaign?.jobs.find(({ job_id }) => job_id === openingId);
  const setup = campaign && getPositionSetup(campaign, openingId);
  if (!campaign || !position || !setup) {
    return <EmptyState title="You cannot change this opening" description="Ask an admin of your organisation." />;
  }
  const parts = { campaign, position, setup, isReadOnly: isReadOnly(setup) };
  return (
    <>
      {parts.isReadOnly && <ReadOnlyNotice {...parts} />}
      {waitingCount > 0 && !setup.finalised_at && (
        <p role="status" className="rounded-lg bg-sun-soft p-4 text-sun-foreground">
          <strong>{count(waitingCount, 'person waits', 'people wait')} for this opening.</strong> Their rounds open when
          you finalise it.
        </p>
      )}
      {step === 'skills' && <SkillsStep {...parts} />}
      {step === 'rounds' && <RoundsStep {...parts} />}
      {step === 'questions' && <RoundsContentStep {...parts} />}
      {step === 'review' && <ReviewStep {...parts} />}
    </>
  );
}

type DetailsStepProps = {
  openingId: string | null;
  hasSetup: boolean;
  render: OpeningSetupSectionProps['renderDetails'];
  onCreated: (openingId: string) => unknown;
};

function DetailsStep({ openingId, hasSetup, render, onCreated }: DetailsStepProps) {
  const router = useRouter();
  const { can } = usePermissions();
  const { goNext, setHasUnsavedChanges } = useSetupNavigation();
  const start = useStartOpeningSetup();

  const goOn = async ({ id, status }: SavedOpening) => {
    // Nothing else of a closed opening can be prepared, and the rest needs one more permission than creating it.
    if (status === 'closed' || !can('campaigns.update')) {
      router.push(`/openings?${new URLSearchParams({ status })}`);
      return;
    }
    if (!hasSetup) {
      // The details are saved already. The next step offers to try again.
      await start.mutateAsync(id).catch((error: Error) => notify.danger(getErrorText(error)));
    }
    if (id !== openingId) onCreated(id);
    goNext();
  };

  return (
    <>
      <StepIntro title="Details">What the job is about. AI suggests the skills from the job description.</StepIntro>
      {render({ openingId, onSaved: goOn, onDirtyChange: setHasUnsavedChanges })}
    </>
  );
}

/** For an opening from before it had a setup of its own, or when starting it failed. */
function StartSetup({ openingId }: { openingId: string }) {
  const start = useStartOpeningSetup();
  return (
    <>
      <EmptyState
        icon={<ListChecksIcon />}
        title="This opening is not prepared yet"
        description="Choose its skills, rounds and questions once. Then every campaign can use it."
        actions={
          <Button
            type="button"
            disabled={start.isPending}
            aria-busy={start.isPending}
            onClick={() => start.mutate(openingId)}
          >
            {start.isPending ? 'Starting…' : 'Prepare this opening'}
          </Button>
        }
      />
      {start.error && <ProblemNotice>{getErrorText(start.error)}</ProblemNotice>}
    </>
  );
}
