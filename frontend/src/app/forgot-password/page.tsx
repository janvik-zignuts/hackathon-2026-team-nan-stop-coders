import type { Metadata } from 'next';
import { Suspense } from 'react';

import { AuthLayout } from '@/features/auth/components/authLayout';
import { ForgotPasswordBack } from '@/features/auth/components/forgotPasswordBack';
import { ForgotPasswordSection } from '@/features/auth/components/forgotPasswordSection';

export const metadata: Metadata = { title: 'Reset your password' };

// Not in the (auth) group: a signed-in person with an expired link must be able to ask for a new one.
export default function ForgotPasswordPage() {
  return (
    <AuthLayout
      headline="Back to your account in a minute"
      text="We send a link to your work email. Nobody at Verviq AI can see your password."
      // The URL is known only at request time.
      back={
        <Suspense>
          <ForgotPasswordBack />
        </Suspense>
      }
    >
      <ForgotPasswordSection />
    </AuthLayout>
  );
}
