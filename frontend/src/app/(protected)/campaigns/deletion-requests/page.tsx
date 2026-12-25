import type { Metadata } from 'next';
import { Suspense } from 'react';

import { CampaignTabs } from '@/features/campaigns/components/campaignTabs';
import { DeletionRequestsSection } from '@/features/campaigns/components/deletionRequestsSection';

export const metadata: Metadata = { title: 'Deletion requests' };

export default function DeletionRequestsPage() {
  return (
    <>
      <CampaignTabs />
      {/* The filters are read from the URL. */}
      <Suspense fallback={<p role="status">Loading…</p>}>
        <DeletionRequestsSection />
      </Suspense>
    </>
  );
}
