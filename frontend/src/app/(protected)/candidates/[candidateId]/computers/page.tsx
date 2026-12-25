import type { Metadata } from 'next';
import { Suspense } from 'react';

import { PageHeader } from '@/components/pageHeader';
import { InterviewComingSoon } from '@/features/candidates/components/interviewComingSoon';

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
  return (
    <>
      <PageHeader
        backLink={{ href: `/candidates/${candidateId}`, label: 'Back to the profile' }}
        title="Set up three computers"
      />
      <InterviewComingSoon />
    </>
  );
}
