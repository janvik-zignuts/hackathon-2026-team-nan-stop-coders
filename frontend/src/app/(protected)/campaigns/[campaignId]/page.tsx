import type { Metadata } from 'next';
import { Suspense } from 'react';

import { CampaignDetailSection } from '@/features/campaigns/components/campaignDetailSection';

export const metadata: Metadata = { title: 'Campaign' };

type PageParams = Pick<PageProps<'/campaigns/[campaignId]'>, 'params'>;

export default function CampaignPage({ params }: PageParams) {
  return (
    <Suspense fallback={<p role="status">Loading…</p>}>
      <CampaignEntry params={params} />
    </Suspense>
  );
}

async function CampaignEntry({ params }: PageParams) {
  const { campaignId } = await params;
  return <CampaignDetailSection campaignId={campaignId} />;
}
