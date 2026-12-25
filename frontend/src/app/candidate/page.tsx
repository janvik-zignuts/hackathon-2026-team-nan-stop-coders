import type { Metadata } from 'next';

import { CandidatePageSection } from '@/features/candidatePortal/components/candidatePageSection';

export const metadata: Metadata = { title: 'Your application', robots: { index: false, follow: false } };

export default function CandidateRoute() {
  return <CandidatePageSection />;
}
