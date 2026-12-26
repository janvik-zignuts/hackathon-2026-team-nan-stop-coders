import type { Metadata } from 'next';
import { Suspense } from 'react';

import { FreshOnReturn } from '@/components/freshOnReturn';
import { UploadSection } from '@/features/campaignOps/components/upload/uploadSection';
import { RouteGuard } from '@/lib/rbac/routeGuard';

export const metadata: Metadata = { title: 'Add many people' };

type PageParams = Pick<PageProps<'/campaigns/[campaignId]/upload'>, 'params'>;

export default function CampaignUploadPage({ params }: PageParams) {
  return (
    <Suspense fallback={<p role="status">Loading…</p>}>
      <UploadEntry params={params} />
    </Suspense>
  );
}

async function UploadEntry({ params }: PageParams) {
  const { campaignId } = await params;
  return (
    // The route's own rule is for reading campaigns. Adding people needs this too.
    <RouteGuard rule={{ permissions: ['candidates.create'] }}>
      <FreshOnReturn>
        <UploadSection campaignId={campaignId} />
      </FreshOnReturn>
    </RouteGuard>
  );
}
