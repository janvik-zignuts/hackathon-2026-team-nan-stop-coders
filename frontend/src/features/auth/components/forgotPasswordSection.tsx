'use client';

import { useSearchParams } from 'next/navigation';
import { useState } from 'react';

import { TextLink } from '@/components/textLink';

import { getLoginPath } from '../paths';
import { AuthHeader } from './authHeader';
import { ForgotPasswordForm } from './forgotPasswordForm';
import { ResetLinkSent } from './resetLinkSent';

export function ForgotPasswordSection() {
  const loginPath = getLoginPath(useSearchParams().get('portal'));
  const [sentTo, setSentTo] = useState<string | null>(null);
  const backLink = (
    <p>
      <TextLink href={loginPath}>Back to log in</TextLink>
    </p>
  );

  if (sentTo) return <ResetLinkSent email={sentTo}>{backLink}</ResetLinkSent>;

  return (
    <>
      <AuthHeader title="Reset your password" description="Enter your work email. We will send you a link." />
      <ForgotPasswordForm onSent={setSentTo} />
      {backLink}
    </>
  );
}
