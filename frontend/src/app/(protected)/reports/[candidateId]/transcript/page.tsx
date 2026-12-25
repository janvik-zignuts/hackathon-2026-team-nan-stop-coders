import type { Metadata } from 'next';

import { ComingSoon } from '@/components/comingSoon';

export const metadata: Metadata = { title: 'Transcript' };

export default function TranscriptPage() {
  return <ComingSoon title="Transcript" description="You will read the whole interview here." />;
}
