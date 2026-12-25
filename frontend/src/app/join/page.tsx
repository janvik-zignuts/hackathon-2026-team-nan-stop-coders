import { cookies } from 'next/headers';
import type { Metadata } from 'next';
import { Suspense } from 'react';

import { AuthLayout } from '@/features/auth/components/authLayout';
import { JoinSection } from '@/features/auth/components/joinSection';
import { JoinStatusView } from '@/features/auth/components/joinStatusView';
import { SESSION_COOKIE } from '@/lib/auth/constants';

export const metadata: Metadata = {
  title: 'Accept your invite',
  // The address holds a secret: keep it out of search engines and out of the Referer header.
  robots: { index: false, follow: false },
  referrer: 'no-referrer',
};

// Not in the (auth) group: its GuestGuard would send a signed-in person away from an invite they just opened.
export default function JoinPage() {
  return (
    <AuthLayout
      headline="Welcome. Your first interview is close"
      text="Add a position, upload a resume and send a link. The interviewers do the rest."
    >
      <Suspense fallback={<JoinStatusView status="checking" />}>
        <JoinEntry />
      </Suspense>
    </AuthLayout>
  );
}

// Reads the cookie below Suspense, so the rest of the page can still be built ahead of time.
async function JoinEntry() {
  const hasSessionCookie = (await cookies()).has(SESSION_COOKIE);
  return <JoinSection hasSessionCookie={hasSessionCookie} />;
}
