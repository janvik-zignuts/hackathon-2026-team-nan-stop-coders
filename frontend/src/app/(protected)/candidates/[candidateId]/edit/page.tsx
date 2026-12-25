import type { Metadata } from 'next';
import { Suspense } from 'react';

import { EditCandidateSection } from '@/features/candidates/components/editCandidateSection';
import { RouteGuard } from '@/lib/rbac/routeGuard';

export const metadata: Metadata = { title: 'Edit candidate' };

type PageParams = Pick<PageProps<'/candidates/[candidateId]/edit'>, 'params'>;

export default function EditCandidatePage({ params }: PageParams) {
  return (
    <Suspense fallback={<p role="status">Loading…</p>}>
      <EditCandidateEntry params={params} />
    </Suspense>
  );
}

async function EditCandidateEntry({ params }: PageParams) {
  const { candidateId } = await params;
  return (
    <RouteGuard rule={{ permissions: ['candidates.update'] }}>
      <EditCandidateSection candidateId={candidateId} />
    </RouteGuard>
  );
}
