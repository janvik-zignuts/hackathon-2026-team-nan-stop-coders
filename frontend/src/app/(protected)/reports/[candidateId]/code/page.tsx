import type { Metadata } from 'next';

import { ComingSoon } from '@/components/comingSoon';

export const metadata: Metadata = { title: 'Coding test' };

export default function CodingReportPage() {
  return <ComingSoon title="Coding test" description="You will see the code a candidate wrote here." />;
}
