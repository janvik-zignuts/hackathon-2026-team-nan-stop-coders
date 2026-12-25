import type { Metadata } from 'next';
import { Suspense } from 'react';

import { CampaignSetupSkeleton } from '@/features/campaigns/components/setup/campaignSetupSkeleton';
import { RouteGuard } from '@/lib/rbac/routeGuard';

import { CampaignSetupEntry } from './campaignSetupEntry';

export const metadata: Metadata = { title: 'Campaign setup' };

export default function CampaignSetupPage({ params }: PageProps<'/campaigns/[campaignId]/setup'>) {
  return (
    // The ID, the step and the position are read from the URL.
    <Suspense fallback={<CampaignSetupSkeleton />}>
      <CampaignSetup params={params} />
    </Suspense>
  );
}

async function CampaignSetup({ params }: Pick<PageProps<'/campaigns/[campaignId]/setup'>, 'params'>) {
  const { campaignId } = await params;
  return (
    <RouteGuard rule={{ permissions: ['campaigns.update'] }}>
      <CampaignSetupEntry campaignId={campaignId} />
    </RouteGuard>
  );
}
