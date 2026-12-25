import type { Metadata } from 'next';
import { Suspense } from 'react';

import { CampaignTabs } from '@/features/campaignOps/components/campaignTabs';
import { MessagesSection } from '@/features/campaignOps/components/messagesSection';

export const metadata: Metadata = { title: 'Messages' };

export default function MessagesPage() {
  return (
    <>
      <CampaignTabs />
      {/* The filters are read from the URL. */}
      <Suspense fallback={<p role="status">Loading…</p>}>
        <MessagesSection />
      </Suspense>
    </>
  );
}
