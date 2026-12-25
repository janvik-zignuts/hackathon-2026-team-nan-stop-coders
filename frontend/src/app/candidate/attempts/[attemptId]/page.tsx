import type { Metadata } from 'next';
import { Suspense } from 'react';

import { AttemptSection } from '@/features/candidatePortal/components/session/attemptSection';

export const metadata: Metadata = { title: 'Your step', robots: { index: false, follow: false } };

type PageParams = Pick<PageProps<'/candidate/attempts/[attemptId]'>, 'params'>;

export default function AttemptPage({ params }: PageParams) {
  return (
    <Suspense fallback={<p role="status">Loading…</p>}>
      <Entry params={params} />
    </Suspense>
  );
}

async function Entry({ params }: PageParams) {
  const { attemptId } = await params;
  return <AttemptSection attemptId={attemptId} />;
}
