import type { Metadata } from 'next';

import { EmptyState } from '@/components/emptyState';
import { PageHeader } from '@/components/pageHeader';

export const metadata: Metadata = { title: 'Candidates' };

// Placeholder: access rules work, the module itself is not built yet.
export default function CandidatesPage() {
  return (
    <>
      <PageHeader title="Candidates" description="People being assessed for your jobs." />
      <EmptyState title="Not built yet" description="Candidates will be listed here." />
    </>
  );
}
