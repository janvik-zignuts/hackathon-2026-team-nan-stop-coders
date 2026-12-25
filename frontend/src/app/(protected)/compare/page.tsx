import type { Metadata } from 'next';

import { ComparisonSection } from '@/features/reports/components/comparisonSection';

export const metadata: Metadata = { title: 'Compare candidates' };

export default function ComparePage() {
  return <ComparisonSection />;
}
