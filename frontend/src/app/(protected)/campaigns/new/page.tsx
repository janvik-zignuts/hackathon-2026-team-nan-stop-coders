import type { Metadata } from 'next';
import { Suspense } from 'react';

import { NewCampaignSection } from '@/features/campaigns/components/newCampaignSection';

export const metadata: Metadata = { title: 'Create a campaign' };

export default function NewCampaignPage() {
  return (
    <Suspense fallback={<p role="status">Loading…</p>}>
      <NewCampaignSection />
    </Suspense>
  );
}
