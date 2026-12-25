import type { Metadata } from 'next';
import { Suspense } from 'react';

import { AllCandidatesSection } from '@/features/campaignOps/components/allCandidatesSection';
import { CampaignTabs } from '@/features/campaignOps/components/campaignTabs';

export const metadata: Metadata = { title: 'All candidates' };

export default function AllCandidatesPage() {
  return (
    <>
      <CampaignTabs />
      {/* The filters are read from the URL. */}
      <Suspense fallback={<p role="status">Loading candidates…</p>}>
        <AllCandidatesSection />
      </Suspense>
    </>
  );
}
