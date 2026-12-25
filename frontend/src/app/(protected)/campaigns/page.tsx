import type { Metadata } from 'next';
import { Suspense } from 'react';

import { CampaignListSection } from '@/features/campaigns/components/campaignListSection';

export const metadata: Metadata = { title: 'Campaigns' };

export default function CampaignsPage() {
  return (
    // The status filter is read from the URL.
    <Suspense fallback={<p role="status">Loading campaigns…</p>}>
      <CampaignListSection />
    </Suspense>
  );
}
