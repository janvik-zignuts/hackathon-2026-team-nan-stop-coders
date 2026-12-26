import type { Metadata } from 'next';
import { Suspense } from 'react';

import { LoadingRegion } from '@/components/skeletons';
import { CampaignTabs } from '@/features/campaignOps/components/campaignTabs';
import { CampaignListHeader } from '@/features/campaigns/components/campaignListHeader';
import { CampaignListSection } from '@/features/campaigns/components/campaignListSection';
import { CampaignListSkeleton } from '@/features/campaigns/components/campaignListSkeleton';

export const metadata: Metadata = { title: 'Campaigns' };

export default function CampaignsPage() {
  return (
    <>
      <CampaignTabs />
      <CampaignListHeader />
      {/* The search, filters and page number are read from the URL. */}
      <Suspense
        fallback={
          <LoadingRegion label="Loading campaigns…">
            <CampaignListSkeleton />
          </LoadingRegion>
        }
      >
        <CampaignListSection />
      </Suspense>
    </>
  );
}
