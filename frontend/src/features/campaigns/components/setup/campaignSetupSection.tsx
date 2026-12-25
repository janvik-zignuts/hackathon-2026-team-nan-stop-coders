'use client';

import { useQueryStates } from 'nuqs';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { PageHeader } from '@/components/pageHeader';
import { Badge } from '@/components/ui/badge';

import { useCampaign } from '../../api/hooks/useCampaign';
import { useUpdateCampaign } from '../../api/hooks/useUpdateCampaign';
import { getName, STATUS_DISPLAY } from '../../display';
import { setupSearchParams, type CampaignStep } from '../../searchParams';
import {
  CAMPAIGN_LABELS,
  getBookmark,
  getCampaignDone,
  getCampaignSteps,
  readBookmark,
  toCampaignStep,
} from '../../setupSteps';
import type { EditableCampaign } from '../../types';
import { CampaignNotFound, isMissingCampaign } from '../campaignNotFound';
import { CampaignSetupSkeleton } from './campaignSetupSkeleton';
import { ChecksStep } from './checksStep';
import { DetailsStep } from './detailsStep';
import { PublishStep } from './publishStep';
import { ReviewersStep } from './reviewersStep';
import { RulesStep } from './rulesStep';
import type { SetupSlots } from './setupContext';
import { SetupFrame, type SetupTarget } from './setupFrame';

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

function Setup({ campaign, slots }: { campaign: EditableCampaign; slots: SetupSlots }) {
  const [params, setParams] = useQueryStates(setupSearchParams);
  const bookmark = useUpdateCampaign(campaign.id);

  const steps = getCampaignSteps(campaign);
  const wanted = params.step ?? readBookmark(campaign.setup.setup_step);
  const step = steps.includes(wanted) ? wanted : steps[0];
  const position = campaign.jobs.find(({ job_id }) => job_id === params.position) ?? campaign.jobs.at(0);

  const move = ({ step: next, position: positionId }: SetupTarget<CampaignStep>) => {
    void setParams({ step: next, ...(positionId && { position: positionId }) }, { history: 'push' });
    // Only a bookmark: when it cannot be saved, nothing is lost and nobody needs to know.
    const setupStep = getBookmark(next);
    if (campaign.status === 'draft' && setupStep > campaign.setup.setup_step)
      bookmark.mutate({ setup_step: setupStep });
  };

  const { label, badge } = STATUS_DISPLAY[campaign.status];

  return (
    <>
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
      <SetupFrame
        slots={slots}
        steps={steps}
        labels={CAMPAIGN_LABELS}
        current={step}
        done={getCampaignDone(campaign)}
        toStep={toCampaignStep}
        onMove={move}
      >
        {step === 'details' && <DetailsStep campaign={campaign} />}
        {step === 'rules' && <RulesStep campaign={campaign} />}
        {step === 'checks' && <ChecksStep campaign={campaign} position={position} />}
        {step === 'reviewers' && <ReviewersStep campaign={campaign} />}
        {step === 'publish' && <PublishStep campaign={campaign} />}
      </SetupFrame>
    </>
  );
}
