import type { Metadata } from 'next';
import { Suspense } from 'react';

import { PageHeader } from '@/components/pageHeader';
import { LoadingRegion } from '@/components/skeletons';
import { CREATE_RULE } from '@/features/campaigns/access';
import { NewCampaignSection } from '@/features/campaigns/components/newCampaignSection';
import { NewCampaignSkeleton } from '@/features/campaigns/components/newCampaignSkeleton';
import { RouteGuard } from '@/lib/rbac/routeGuard';

export const metadata: Metadata = { title: 'Create a campaign' };

export default function NewCampaignPage() {
  return (
    <RouteGuard rule={CREATE_RULE}>
      <PageHeader title="Create a campaign" description="Give it a name. Nobody sees it until you publish." />
      <Suspense
        fallback={
          <LoadingRegion label="Loading the form…">
            <NewCampaignSkeleton />
          </LoadingRegion>
        }
      >
        <NewCampaignSection />
      </Suspense>
    </RouteGuard>
  );
}
