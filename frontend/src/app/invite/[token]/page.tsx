import type { Metadata } from 'next';
import { Suspense } from 'react';

import { InviteSection } from '@/features/invites/components/inviteSection';

export const metadata: Metadata = {
  title: 'Your interview',
  // The address holds the candidate's credential: keep it out of search engines and out of the Referer header.
  robots: { index: false, follow: false },
  referrer: 'no-referrer',
};

export default function InvitePage({ params }: PageProps<'/invite/[token]'>) {
  return (
    <main className="mx-auto flex min-h-dvh max-w-lg flex-col justify-center gap-6 p-4">
      <p className="font-heading text-xl font-medium">Verviq AI</p>
      <Suspense
        fallback={
          <p role="status" className="text-muted-foreground">
            Checking your invitation…
          </p>
        }
      >
        <InviteEntry params={params} />
      </Suspense>
    </main>
  );
}

async function InviteEntry({ params }: Pick<PageProps<'/invite/[token]'>, 'params'>) {
  const { token } = await params;
  return <InviteSection token={token} />;
}
