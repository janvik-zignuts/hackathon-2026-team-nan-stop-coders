import type { Metadata } from 'next';

import { EmptyState } from '@/components/emptyState';
import { PageHeader } from '@/components/pageHeader';

export const metadata: Metadata = { title: 'Reports' };

// Placeholder: access rules work, the module itself is not built yet.
export default function ReportsPage() {
  return (
    <>
      <PageHeader title="Reports" description="Scores and comparisons for completed interviews." />
      <EmptyState title="Not built yet" description="Reports will be listed here." />
    </>
  );
}
