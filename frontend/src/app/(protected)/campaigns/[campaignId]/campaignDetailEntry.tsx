'use client';

import { CampaignPeopleSection } from '@/features/campaignPeople/components/campaignPeopleSection';
import { CampaignResultsSection } from '@/features/campaignPeople/components/campaignResultsSection';
import { CampaignDetailSection } from '@/features/campaigns/components/detail/campaignDetailSection';

/** Joins the features of the page. A client component, because the server cannot pass functions to one. */
export function CampaignDetailEntry({ campaignId }: { campaignId: string }) {
  return (
    <CampaignDetailSection
      campaignId={campaignId}
      renderCandidates={(props) => <CampaignPeopleSection {...props} />}
      renderResults={({ jobs }) => <CampaignResultsSection campaignId={campaignId} jobs={jobs} />}
    />
  );
}
