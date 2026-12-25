import type { Metadata } from 'next';
import { Suspense } from 'react';

import { ProblemSection } from '@/features/codingTests/components/problemSection';
import { RouteGuard } from '@/lib/rbac/routeGuard';

export const metadata: Metadata = { title: 'Edit a problem' };

export default function EditProblemPage({ params }: PageProps<'/templates/coding/problems/[problemId]'>) {
  return (
    <Suspense fallback={<p role="status">Loading the problem…</p>}>
      <RouteGuard rule={{ permissions: ['templates.update'] }}>
        <ProblemEntry params={params} />
      </RouteGuard>
    </Suspense>
  );
}

async function ProblemEntry({ params }: Pick<PageProps<'/templates/coding/problems/[problemId]'>, 'params'>) {
  const { problemId } = await params;
  return <ProblemSection problemId={problemId} />;
}
