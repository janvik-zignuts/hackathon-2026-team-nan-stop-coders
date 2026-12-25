import type { Metadata } from 'next';
import { Suspense } from 'react';

import { SetupSection } from '@/features/campaigns/components/setup/setupSection';
import { RouteGuard } from '@/lib/rbac/routeGuard';

export const metadata: Metadata = { title: 'Campaign setup' };

type PageParams = Pick<PageProps<'/campaigns/[campaignId]/setup'>, 'params'>;

export default function CampaignSetupPage({ params }: PageParams) {
  return (
    <Suspense fallback={<p role="status">Loading…</p>}>
      <SetupEntry params={params} />
    </Suspense>
  );
}

async function SetupEntry({ params }: PageParams) {
  const { campaignId } = await params;
  return (
    // The route's own rule is for reading campaigns. Setting one up needs this too.
    <RouteGuard rule={{ permissions: ['campaigns.update'] }}>
      <SetupSection campaignId={campaignId} />
    </RouteGuard>
  );
}
