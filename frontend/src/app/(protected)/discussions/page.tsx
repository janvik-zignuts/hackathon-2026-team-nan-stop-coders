import type { Metadata } from 'next';

import { ComingSoon } from '@/components/comingSoon';

export const metadata: Metadata = { title: 'Group discussions' };

export default function DiscussionsPage() {
  return <ComingSoon title="Group discussions" description="You will set up group discussions here." />;
}
