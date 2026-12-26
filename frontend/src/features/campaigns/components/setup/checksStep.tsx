'use client';

import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { ConfirmDialog } from '@/components/confirmDialog';
import { EmptyState } from '@/components/emptyState';
import { OptionCard } from '@/components/optionCard';
import { Button } from '@/components/ui/button';
import { stepLabels } from '@/lib/roundKind';

import { useNotice } from '../../api/hooks/useNotice';
import { useSetMonitoring } from '../../api/hooks/useSetMonitoring';
import { getErrorText, getTitle } from '../../display';
import type { EditableCampaign, Monitoring, Notice, Position } from '../../types';
import { PositionPicker } from './positionPicker';
import { useSetupNavigation } from './setupContext';
import { ProblemNotice, StepFooter, StepIntro } from './setupParts';

const OPTIONS: { value: Monitoring; label: string; description: string }[] = [
  {
    value: 'screen',
    label: 'Screen only',
    description: 'Notes when someone leaves the screen, uses another window or pastes text.',
  },
  {
    value: 'screen_camera',
    label: 'Screen and camera',
    description: 'Also notes when no face, or more than one face, is seen. The picture never leaves their computer.',
  },
];

type ChecksStepProps = { campaign: EditableCampaign; position: Position | undefined };

/** Saved with the click. The same choice counts for every position. */
export function ChecksStep({ campaign, position }: ChecksStepProps) {
  const { goNext, goTo } = useSetupNavigation();
  const setMonitoring = useSetMonitoring(campaign.id);
  const [asked, setAsked] = useState<Monitoring | null>(null);
  const { monitoring } = campaign.setup;

  // Shows the choice at once, while it is being saved.
  const current = setMonitoring.isPending ? setMonitoring.variables : monitoring;
  const save = (value: Monitoring) => setMonitoring.mutate(value, { onSettled: () => setAsked(null) });

  return (
    <>
      <StepIntro title="Fair-play checks">
        Choose what is noticed while people answer. A note never changes a score and never rejects anyone.
      </StepIntro>
      {!monitoring || !position ? (
        <EmptyState
          title="Choose an opening first"
          description="The checks belong to the rounds of the openings in this campaign."
          actions={
            <Button type="button" variant="outline" onClick={() => goTo('details')}>
              Go to positions
            </Button>
          }
        />
      ) : (
        <>
          <fieldset disabled={setMonitoring.isPending} className="flex min-w-0 flex-col gap-3">
            <legend className="sr-only">What to check</legend>
            {OPTIONS.map(({ value, label, description }) => (
              <OptionCard
                key={value}
                type="radio"
                name="monitoring"
                checked={current === value}
                // After publishing, people who did not start yet must accept a new notice, so ask first.
                onChange={() => (campaign.status === 'draft' ? save(value) : setAsked(value))}
                description={description}
              >
                {label}
              </OptionCard>
            ))}
          </fieldset>
          {setMonitoring.error && <ProblemNotice>{getErrorText(setMonitoring.error)}</ProblemNotice>}
          {campaign.jobs.length > 1 && (
            <PositionPicker
              positions={campaign.jobs}
              value={position.job_id}
              onSelect={(positionId) => goTo('checks', positionId)}
            />
          )}
          <NoticePreview campaignId={campaign.id} position={position} />
        </>
      )}
      <StepFooter label="Continue" onContinue={goNext} isBusy={setMonitoring.isPending} />
      <ConfirmDialog
        open={asked !== null}
        onOpenChange={(open) => !open && setAsked(null)}
        title="Change the checks?"
        description="People who have not started yet must read and accept the new notice first."
        confirmLabel="Change the checks"
        confirmVariant="default"
        isConfirming={setMonitoring.isPending}
        onConfirm={() => asked && save(asked)}
      />
    </>
  );
}

function NoticePreview({ campaignId, position }: { campaignId: string; position: Position }) {
  const notice = useNotice(campaignId, position.job_id);
  return (
    <section aria-labelledby="notice-preview" className="flex flex-col gap-3">
      <div>
        <h3 id="notice-preview">What candidates read</h3>
        <p className="text-muted-foreground">
          These are the exact words for {getTitle(position)}. People read them before anything is checked.
        </p>
      </div>
      <AsyncContent
        data={notice.data}
        error={notice.error}
        onRetry={() => void notice.refetch()}
        loadingLabel="Loading the notice…"
      >
        {({ data_notice, steps }) => (
          <div className="flex flex-col gap-3">
            <NoticeText label="Before applying" notice={data_notice} />
            {steps.map(({ step_id, kind, notice: stepNotice }) => (
              <NoticeText key={step_id} label={`Before: ${stepLabels[kind]}`} notice={stepNotice} />
            ))}
          </div>
        )}
      </AsyncContent>
    </section>
  );
}

function NoticeText({ label, notice }: { label: string; notice: Notice }) {
  return (
    <details className="rounded-lg bg-muted px-4 py-2">
      <summary className="cursor-pointer py-2 font-bold">
        {label}: {notice.title}
      </summary>
      <div className="flex flex-col gap-4 py-3">
        {notice.sections.map(({ heading, items }) => (
          <div key={heading}>
            <h4 className="font-bold">{heading}</h4>
            <ul className="list-disc space-y-1 pl-5">
              {items.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </details>
  );
}
