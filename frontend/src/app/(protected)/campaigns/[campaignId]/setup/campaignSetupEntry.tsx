'use client';

import { CampaignQuestionsSection } from '@/features/campaignQuestions/components/campaignQuestionsSection';
import { CampaignSetupSection } from '@/features/campaigns/components/setup/campaignSetupSection';

/** Joins the features of the page. A client component, because the server cannot pass functions to one. */
export function CampaignSetupEntry({ campaignId }: { campaignId: string }) {
  return (
    <CampaignSetupSection
      campaignId={campaignId}
      renderQuestions={(props) => <CampaignQuestionsSection {...props} />}
    />
  );
}
