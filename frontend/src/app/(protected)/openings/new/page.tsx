import type { Metadata } from 'next';
import { Suspense } from 'react';

import { CampaignSetupSkeleton } from '@/features/campaigns/components/setup/campaignSetupSkeleton';
import { RouteGuard } from '@/lib/rbac/routeGuard';

import { OpeningSetupEntry } from './openingSetupEntry';

export const metadata: Metadata = { title: 'Prepare an opening' };

export default function NewJobPage({ searchParams }: PageProps<'/openings/new'>) {
  return (
    <Suspense fallback={<CampaignSetupSkeleton label="Loading the opening…" />}>
      <NewJobEntry searchParams={searchParams} />
    </Suspense>
  );
}

// The route rule only checks module access, since this one page both creates and edits an opening:
// it picks its own permission here depending on which this request is.
async function NewJobEntry({ searchParams }: Pick<PageProps<'/openings/new'>, 'searchParams'>) {
  const { id } = await searchParams;
  const isEditing = typeof id === 'string' && id.length > 0;

  return (
    <RouteGuard rule={{ permissions: [isEditing ? 'campaigns.update' : 'campaigns.create'] }}>
      {/* The opening and the step are read from the URL. */}
      <OpeningSetupEntry />
    </RouteGuard>
  );
}
