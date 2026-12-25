import type { Metadata } from 'next';
import { Suspense } from 'react';

import { AllCandidatesSection } from '@/features/campaigns/components/allCandidatesSection';

export const metadata: Metadata = { title: 'All candidates' };

export default function AllCandidatesPage() {
  return (
    // The filters are read from the URL.
    <Suspense fallback={<p role="status">Loading candidates…</p>}>
      <AllCandidatesSection />
    </Suspense>
  );
}
