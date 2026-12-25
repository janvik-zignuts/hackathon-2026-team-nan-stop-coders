import type { Metadata } from 'next';
import { Suspense } from 'react';

import { CandidateListSection } from '@/features/candidates/components/candidateListSection';

export const metadata: Metadata = { title: 'Candidates' };

export default function CandidatesPage() {
  return (
    // The search and the filters are read from the URL.
    <Suspense fallback={<p role="status">Loading candidates…</p>}>
      <CandidateListSection />
    </Suspense>
  );
}
