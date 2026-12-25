import type { Metadata } from 'next';

import { ResetPasswordSection } from '@/features/auth/components/resetPasswordSection';

export const metadata: Metadata = {
  title: 'Choose a new password',
  // The address holds a secret: keep it out of search engines and out of the Referer header.
  robots: { index: false, follow: false },
  referrer: 'no-referrer',
};

// Not in the (auth) group: its GuestGuard would send a signed-in person away from a link they just opened.
export default function ResetPasswordPage() {
  return <ResetPasswordSection />;
}
