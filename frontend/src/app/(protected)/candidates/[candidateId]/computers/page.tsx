import type { Metadata } from 'next';

import { ComingSoon } from '@/components/comingSoon';

export const metadata: Metadata = { title: 'Set up three computers' };

export default function ComputersPage() {
  return (
    <ComingSoon
      title="Set up three computers"
      backLink={{ href: '/candidates', label: 'Back to candidates' }}
      description="You will connect three computers for one interview here."
    />
  );
}
