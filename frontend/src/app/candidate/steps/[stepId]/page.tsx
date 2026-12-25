import type { Metadata } from 'next';
import { Suspense } from 'react';

import { StepStartSection } from '@/features/candidatePortal/components/session/stepStartSection';

export const metadata: Metadata = { title: 'Get ready', robots: { index: false, follow: false } };

type PageParams = Pick<PageProps<'/candidate/steps/[stepId]'>, 'params'>;

export default function StepStartPage({ params }: PageParams) {
  return (
    <Suspense fallback={<p role="status">Loading…</p>}>
      <Entry params={params} />
    </Suspense>
  );
}

async function Entry({ params }: PageParams) {
  const { stepId } = await params;
  return <StepStartSection stepId={stepId} />;
}
