'use client';

import { useQueryStates } from 'nuqs';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { PageHeader } from '@/components/pageHeader';
import { SelectField } from '@/components/selectField';

import { useCampaign } from '../api/hooks/useCampaign';
import { useCampaigns } from '../api/hooks/useCampaigns';
import { campaignChoiceSearchParams, candidateListSearchParams } from '../searchParams';
import { CampaignCandidatesSection } from './campaignCandidatesSection';
import { CandidateTypes } from './candidateTypes';

/** The server lists candidates one campaign at a time, so a campaign is chosen first. */
export function AllCandidatesSection() {
  // 100 is the most the server gives at once.
  const campaigns = useCampaigns({ page: 1, page_size: 100 });
  const [{ campaign: chosen }, setChoice] = useQueryStates(campaignChoiceSearchParams);
  const [, setFilters] = useQueryStates(candidateListSearchParams);

  return (
    <>
      <PageHeader
        title="All candidates"
        description="Choose a campaign to see who applied."
        backLink={{ href: '/campaigns', label: 'Back to campaigns' }}
      />
      <AsyncContent
        data={campaigns.data}
        error={campaigns.error}
        onRetry={() => void campaigns.refetch()}
        loadingLabel="Loading campaigns…"
      >
        {({ items }) => {
          const published = items.filter((item) => item.status !== 'draft');
          if (!published.length) {
            return (
              <EmptyState
                title="No published campaigns"
                description="Candidates appear here after you publish a campaign."
              />
            );
          }
          const current = published.find((item) => item.id === chosen) ?? published[0];
          return (
            <>
              <SelectField
                label="Campaign"
                containerClassName="max-w-md"
                value={current.id}
                onValueChange={(next) => {
                  void setFilters(null);
                  void setChoice({ campaign: next });
                }}
                options={published.map((item) => ({ value: item.id, label: item.name }))}
              />
              <Candidates key={current.id} campaignId={current.id} />
            </>
          );
        }}
      </AsyncContent>
      <CandidateTypes />
    </>
  );
}

function Candidates({ campaignId }: { campaignId: string }) {
  const campaign = useCampaign(campaignId);
  return (
    <AsyncContent data={campaign.data} error={campaign.error} onRetry={() => void campaign.refetch()}>
      {(data) => <CampaignCandidatesSection campaign={data} />}
    </AsyncContent>
  );
}
