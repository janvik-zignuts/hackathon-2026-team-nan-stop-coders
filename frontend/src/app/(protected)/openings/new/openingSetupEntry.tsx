'use client';

import { CampaignQuestionsSection } from '@/features/campaignQuestions/components/campaignQuestionsSection';
import { OpeningSetupSection } from '@/features/campaigns/components/setup/openingSetupSection';
import { JobFormSection } from '@/features/jobs/components/jobFormSection';

/** Joins the features of the page. A client component, because the server cannot pass functions to one. */
export function OpeningSetupEntry() {
  return (
    <OpeningSetupSection
      renderDetails={({ openingId, ...props }) => <JobFormSection jobId={openingId} {...props} />}
      renderQuestions={(props) => <CampaignQuestionsSection {...props} />}
    />
  );
}
