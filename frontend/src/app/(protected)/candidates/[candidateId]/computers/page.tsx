import type { Metadata } from 'next';
import { Suspense } from 'react';

import { ScreenSetupSection } from '@/features/candidates/components/screenSetupSection';

export const metadata: Metadata = { title: 'Set up three computers' };

type PageParams = Pick<PageProps<'/candidates/[candidateId]/computers'>, 'params'>;

export default function ComputersPage({ params }: PageParams) {
  return (
    <Suspense fallback={<p role="status">Loading…</p>}>
      <ComputersEntry params={params} />
    </Suspense>
  );
}

async function ComputersEntry({ params }: PageParams) {
  const { candidateId } = await params;
  return <ScreenSetupSection candidateId={candidateId} />;
}
