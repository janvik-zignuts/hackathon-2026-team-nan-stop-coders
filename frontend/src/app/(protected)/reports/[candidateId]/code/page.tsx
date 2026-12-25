import type { Metadata } from 'next';

import { ComingSoon } from '@/components/comingSoon';

export const metadata: Metadata = { title: 'Coding test' };

export default function CodingReportPage() {
  return (
    <ComingSoon
      title="Coding test"
      backLink={{ href: '/candidates', label: 'Back to candidates' }}
      description="You will see the code a candidate wrote here."
    />
  );
}
