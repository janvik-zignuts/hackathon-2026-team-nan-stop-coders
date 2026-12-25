import type { Metadata } from 'next';
import { Suspense } from 'react';

import { PageHeader } from '@/components/pageHeader';
import { JobFormSection } from '@/features/jobs/components/jobFormSection';
import { RouteGuard } from '@/lib/rbac/routeGuard';

export const metadata: Metadata = { title: 'Create an opening' };

export default function NewJobPage({ searchParams }: PageProps<'/openings/new'>) {
  return (
    <Suspense fallback={<p role="status">Loading the form…</p>}>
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
      <PageHeader
        backLink={{ href: '/openings', label: 'Back to openings' }}
        title={isEditing ? 'Edit opening' : 'Create an opening'}
        description="Tell us about the opening, then add the skills to assess."
      />
      {/* The opening to edit is read from the URL. */}
      <JobFormSection />
    </RouteGuard>
  );
}
