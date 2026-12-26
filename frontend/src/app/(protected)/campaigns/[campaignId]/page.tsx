import type { Metadata } from 'next';
import { Suspense } from 'react';

import { CampaignDetailSkeleton } from '@/features/campaigns/components/detail/campaignDetailSkeleton';

import { CampaignDetailEntry } from './campaignDetailEntry';

export const metadata: Metadata = { title: 'Campaign' };

export default function CampaignPage({ params }: PageProps<'/campaigns/[campaignId]'>) {
  return (
    // The ID, the tab and the filters are read from the URL.
    <Suspense fallback={<CampaignDetailSkeleton />}>
      <CampaignDetail params={params} />
    </Suspense>
  );
}

async function CampaignDetail({ params }: Pick<PageProps<'/campaigns/[campaignId]'>, 'params'>) {
  const { campaignId } = await params;
  return <CampaignDetailEntry campaignId={campaignId} />;
}
