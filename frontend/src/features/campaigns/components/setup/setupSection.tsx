'use client';

import { useQueryStates } from 'nuqs';
import { useRef } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { FilterPills } from '@/components/filterPills';
import { PageHeader } from '@/components/pageHeader';

import { useCampaign } from '../../api/hooks/useCampaign';
import { SETUP_STEPS, setupSearchParams, type SetupStepName } from '../../searchParams';
import type { Campaign, Setup } from '../../types';
import { DetailsStep } from './detailsStep';
import { PublishStep } from './publishStep';

const STEP_LABELS: Record<SetupStepName, string> = { details: '1. Details and jobs', publish: '2. Publish' };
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
  const detailsForm = useRef<HTMLFormElement>(null);
  // AI has started on the jobs, so the details were complete.
  const step = params.step ?? (setup.setup_step > 0 ? 'publish' : 'details');

  const show = (next: SetupStepName) => {
    void setParams({ step: next });
    window.scrollTo({ top: 0 });
  };

  return (
    <>
      <PageHeader
        title={campaign.name || 'New campaign'}
        description={campaign.status === 'draft' ? 'Add the details and jobs, then publish it.' : 'Edit the campaign.'}
      />
      {campaign.status === 'closed' ? (
        <p>This campaign is closed, so it can no longer change. Copy it to hire again.</p>
      ) : (
        <>
          <FilterPills
            label="Setup steps"
            options={STEP_OPTIONS}
            value={step}
            // The same as "Next": what was typed is saved first.
            onValueChange={(next) => {
              if (next === 'publish' && detailsForm.current) detailsForm.current.requestSubmit();
              else show(next);
            }}
          />
          {step === 'details' ? (
            // Built again only when what it shows changes on the server.
            <DetailsStep
              key={JSON.stringify([
                campaign.name,
                campaign.description,
                campaign.opens_on,
                campaign.closes_on,
                campaign.registration_enabled,
                campaign.jobs.map((item) => ({ ...item, steps: undefined })),
              ])}
              formRef={detailsForm}
              campaign={campaign}
              setup={setup}
              onNext={() => show('publish')}
            />
          ) : (
            <PublishStep campaign={campaign} setup={setup} onBack={() => show('details')} />
          )}
        </>
      )}
    </>
  );
}
