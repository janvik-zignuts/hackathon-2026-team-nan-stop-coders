import type { Metadata } from 'next';

import { EmptyState } from '@/components/emptyState';
import { PageHeader } from '@/components/pageHeader';

export const metadata: Metadata = { title: 'New job' };

// Placeholder: access rules work, the module itself is not built yet.
export default function NewJobPage() {
  return (
    <>
      <PageHeader title="New job" description="Create a job for your organisation." />
      <EmptyState title="Not built yet" description="The job form will be here." />
    </>
  );
}
