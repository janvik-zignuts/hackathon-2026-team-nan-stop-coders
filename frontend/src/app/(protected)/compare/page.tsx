import type { Metadata } from 'next';
import { Suspense } from 'react';

import { ComparisonSection } from '@/features/reports/components/comparisonSection';
import { ComparisonSkeleton } from '@/features/reports/components/comparisonSkeleton';

export const metadata: Metadata = { title: 'Compare candidates' };

export default function ComparePage() {
  return (
    // Who to compare is read from the URL.
    <Suspense fallback={<ComparisonSkeleton />}>
      <ComparisonSection />
    </Suspense>
  );
}
