'use client';

import { useState } from 'react';

import { AuthHeader } from './authHeader';
import { ForgotPasswordForm } from './forgotPasswordForm';
import { ResetLinkSent } from './resetLinkSent';

export function ForgotPasswordSection() {
  const [sentTo, setSentTo] = useState<string | null>(null);

  if (sentTo) return <ResetLinkSent email={sentTo} />;

  return (
    <>
      <AuthHeader title="Reset your password" description="Enter your work email. We will send you a link." />
      <ForgotPasswordForm onSent={setSentTo} />
    </>
  );
}
