import type { Metadata } from 'next';
import { Suspense } from 'react';

import { InterviewShell } from '@/features/interview/components/interviewShell';
import { OpenLink } from '@/features/interview/components/openLink';

export const metadata: Metadata = {
  title: 'Your interview',
  // The address holds the candidate's credential: keep it out of search engines and out of the Referer header.
  robots: { index: false, follow: false },
  referrer: 'no-referrer',
};

export default function InterviewLinkPage({ params }: PageProps<'/interview/[token]'>) {
  return (
    <Suspense
      fallback={
        <InterviewShell>
          <p role="status" className="m-auto text-muted-foreground">
            Opening your interview…
          </p>
        </InterviewShell>
      }
    >
      <LinkEntry params={params} />
    </Suspense>
  );
}

async function LinkEntry({ params }: Pick<PageProps<'/interview/[token]'>, 'params'>) {
  const { token } = await params;
  return <OpenLink token={token} />;
}
