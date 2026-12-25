'use client';

import { useQueryStates } from 'nuqs';
import { useState, type ContextType } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { ConfirmDialog } from '@/components/confirmDialog';
import { EmptyState } from '@/components/emptyState';
import { FilterPills } from '@/components/filterPills';
import { PageHeader } from '@/components/pageHeader';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { useCampaign } from '../../api/hooks/useCampaign';
import { SETUP_STEPS, setupSearchParams, type SetupStepName } from '../../searchParams';
import type { Campaign, Setup } from '../../types';
import { DetailsStep } from './detailsStep';
import { PublishStep } from './publishStep';
import { QuestionsStep } from './questionsStep';
import { RulesForm } from './rulesForm';
import { SkillsForm } from './skillsForm';
import { StepsForm } from './stepsForm';
import { Suggestions } from './suggestions';
import { saveFirstText, UnsavedContext } from './unsavedChanges';

const STEP_LABELS: Record<SetupStepName, string> = {
  details: '1. Details and jobs',
  skills: '2. Who and what',
  questions: '3. Questions',
  publish: '4. Publish',
};
/** The buttons under a step. "Details and jobs" has its own, beside Save. */
const STEP_BUTTONS: Partial<
  Record<SetupStepName, Partial<Record<'back' | 'next', { step: SetupStepName; label: string }>>>
> = {
  skills: {
    back: { step: 'details', label: 'Back: details and jobs' },
    next: { step: 'questions', label: 'Next: questions' },
  },
  questions: {
    back: { step: 'skills', label: 'Back: who and what' },
    next: { step: 'publish', label: 'Next: publish' },
  },
  publish: { back: { step: 'questions', label: 'Back: questions' } },
};
const STEP_OPTIONS = SETUP_STEPS.map((value) => ({ value, label: STEP_LABELS[value] }));

export function SetupSection({ campaignId }: { campaignId: string }) {
  const campaign = useCampaign(campaignId);
  return (
    <AsyncContent
      data={campaign.data}
      error={campaign.error}
      onRetry={() => void campaign.refetch()}
      loadingLabel="Loading the campaign…"
    >
      {(data) =>
        data.setup ? (
          <SetupScreens campaign={data} setup={data.setup} />
        ) : (
          <EmptyState title="You cannot edit this campaign" description="Ask your organisation admin for access." />
        )
      }
    </AsyncContent>
  );
}

function SetupScreens({ campaign, setup }: { campaign: Campaign; setup: Setup }) {
  const [params, setParams] = useQueryStates(setupSearchParams, { history: 'push' });
  const [unsaved] = useState<ContextType<typeof UnsavedContext>>(() => new Map());
  const [leaving, setLeaving] = useState<{ step: SetupStepName; job: string | null } | null>(null);
  const step = params.step ?? SETUP_STEPS[setup.setup_step] ?? 'details';
  const job = campaign.jobs.find((item) => item.job_id === params.job) ?? campaign.jobs[0];
  const jobSetup = setup.jobs.find((item) => item.job_id === job?.job_id);
  const isClosed = campaign.status === 'closed';
  const { back, next: forward } = STEP_BUTTONS[step] ?? {};

  const show = (next: { step: SetupStepName; job: string | null }) => {
    setLeaving(null);
    void setParams(next);
    window.scrollTo({ top: 0 });
  };
  // A further step needs this one saved. Going back, or to another job, only asks before it throws something away.
  const go = (nextStep: SetupStepName, nextJob: string | null = params.job) => {
    const next = { step: nextStep, job: nextJob };
    const isFurther = SETUP_STEPS.indexOf(nextStep) > SETUP_STEPS.indexOf(step);
    if (isFurther && unsaved.size) notify.warning(saveFirstText(unsaved.values()));
    else if ([...unsaved.values()].some((editor) => editor.isDirty)) setLeaving(next);
    else show(next);
  };

  const jobPills = campaign.jobs.length > 1 && job && (
    <FilterPills
      label="Choose a job"
      options={campaign.jobs.map((item, index) => ({ value: item.job_id, label: item.title || `Job ${index + 1}` }))}
      value={job.job_id}
      onValueChange={(next) => go(step, next)}
    />
  );
  const needsJob = <p>Add a job in &quot;Details and jobs&quot; first.</p>;

  return (
    <UnsavedContext value={unsaved}>
      <PageHeader
        title={campaign.name || 'New campaign'}
        description={campaign.status === 'draft' ? 'Set up the campaign, then publish it.' : 'Edit the campaign.'}
        backLink={
          campaign.status === 'draft'
            ? { href: '/campaigns', label: 'Back to campaigns' }
            : { href: `/campaigns/${campaign.id}`, label: 'Back to the campaign' }
        }
      />
      <FilterPills label="Setup steps" options={STEP_OPTIONS} value={step} onValueChange={(next) => go(next)} />
      {isClosed ? (
        <p>This campaign is closed, so it can no longer change. Copy it to hire again.</p>
      ) : (
        <>
          {step === 'details' && (
            // Built again only when what it shows changes on the server.
            <DetailsStep
              key={JSON.stringify([
                campaign.name,
                campaign.description,
                campaign.opens_on,
                campaign.closes_on,
                campaign.registration_enabled,
                setup.first_step_access,
                campaign.jobs.map((item) => ({ ...item, steps: undefined })),
              ])}
              campaign={campaign}
              setup={setup}
              onNext={() => go('skills')}
            />
          )}
          {step === 'skills' && (
            <>
              <RulesForm key={JSON.stringify(setup.rules)} campaign={campaign} setup={setup} />
              {jobPills}
              {job && jobSetup ? (
                <>
                  <Suggestions key={`suggest-${job.job_id}`} campaign={campaign} job={job} setup={jobSetup} />
                  <SkillsForm
                    key={`skills-${job.job_id}-${JSON.stringify(jobSetup.skills)}`}
                    campaign={campaign}
                    setup={setup}
                    job={jobSetup}
                  />
                  <StepsForm
                    key={`steps-${job.job_id}-${JSON.stringify(job.steps)}`}
                    campaign={campaign}
                    setup={setup}
                    job={jobSetup}
                    steps={job.steps}
                  />
                </>
              ) : (
                needsJob
              )}
            </>
          )}
          {step === 'questions' && (
            <>
              {jobPills}
              {job && jobSetup ? (
                <QuestionsStep key={job.job_id} campaign={campaign} job={job} setup={jobSetup} />
              ) : (
                needsJob
              )}
            </>
          )}
          {step === 'publish' && (
            <PublishStep campaign={campaign} setup={setup} onFix={(next, jobId) => go(next, jobId)} />
          )}
          {(back || forward) && (
            <nav aria-label="Previous and next step" className="flex flex-wrap justify-between gap-3">
              {back && (
                <Button type="button" variant="outline" className="max-sm:w-full" onClick={() => go(back.step)}>
                  {back.label}
                </Button>
              )}
              {forward && (
                <Button type="button" className="max-sm:w-full" onClick={() => go(forward.step)}>
                  {forward.label}
                </Button>
              )}
            </nav>
          )}
        </>
      )}
      <ConfirmDialog
        open={!!leaving}
        onOpenChange={(open) => !open && setLeaving(null)}
        title="Leave without saving?"
        description="Your changes on this screen are lost."
        confirmLabel="Leave"
        onConfirm={() => leaving && show(leaving)}
      />
    </UnsavedContext>
  );
}
