import { cookies } from 'next/headers';
import type { Metadata } from 'next';

import { AuthLayout } from '@/features/auth/components/authLayout';
import { JoinSection } from '@/features/auth/components/joinSection';
import { SESSION_COOKIE } from '@/lib/auth/constants';

export const metadata: Metadata = {
  title: 'Accept your invite',
  // The address holds a secret: keep it out of search engines and out of the Referer header.
  robots: { index: false, follow: false },
  referrer: 'no-referrer',
};

// Not in the (auth) group: its GuestGuard would send a signed-in person away from an invite they just opened.
export default async function JoinPage() {
  const hasSessionCookie = (await cookies()).has(SESSION_COOKIE);
  return (
    <AuthLayout
      headline="Welcome. Your first interview is close"
      text="Add a position, upload a resume and send a link. The interviewers do the rest."
    >
      <JoinSection hasSessionCookie={hasSessionCookie} />
    </AuthLayout>
  );
}
