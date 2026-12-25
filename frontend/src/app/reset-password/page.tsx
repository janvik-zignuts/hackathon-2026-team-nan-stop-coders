import { cookies } from 'next/headers';
import type { Metadata } from 'next';
import { Suspense } from 'react';

import { AuthLayout } from '@/features/auth/components/authLayout';
import { ResetPasswordSection } from '@/features/auth/components/resetPasswordSection';
import { SESSION_COOKIE } from '@/lib/auth/constants';

export const metadata: Metadata = {
  title: 'Choose a new password',
  // The address holds a secret: keep it out of search engines and out of the Referer header.
  robots: { index: false, follow: false },
  referrer: 'no-referrer',
};

// Not in the (auth) group: its GuestGuard would send a signed-in person away from a link they just opened.
export default function ResetPasswordPage() {
  return (
    <AuthLayout
      headline="Back to your candidates in a minute"
      text="We send a link to your work email. Nobody at Verviq AI can see your password."
    >
      {/* Empty while it loads, the same as the section before it has read the link. */}
      <Suspense fallback={null}>
        <ResetPasswordEntry />
      </Suspense>
    </AuthLayout>
  );
}

// Reads the cookie below Suspense, so the rest of the page can still be built ahead of time.
async function ResetPasswordEntry() {
  const hasSessionCookie = (await cookies()).has(SESSION_COOKIE);
  return <ResetPasswordSection hasSessionCookie={hasSessionCookie} />;
}
