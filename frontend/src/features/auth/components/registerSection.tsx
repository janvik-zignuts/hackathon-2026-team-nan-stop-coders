'use client';

import { MailOpenIcon } from 'lucide-react';
import { useState } from 'react';

import { TextLink } from '@/components/textLink';
import { LOGIN_PATHS } from '@/lib/rbac/routes';

import { AuthHeader } from './authHeader';
import { AuthStatus } from './authStatus';
import { RegisterForm } from './registerForm';

/** The registration form. Once it is accepted, the person sets a password from the link in their email. */
export function RegisterSection() {
  const [sentTo, setSentTo] = useState<string | null>(null);

  if (sentTo) {
    return (
      <AuthStatus
        icon={<MailOpenIcon />}
        title="Check your email"
        description={`Your organisation is registered. We sent an invite link to ${sentTo}. Open it to set your password.`}
      >
        <p className="text-sm text-muted-foreground">
          Can&apos;t find it? Check your spam folder. The link works once and for 7 days.
        </p>
      </AuthStatus>
    );
  }

  return (
    <>
      <AuthHeader
        title="Register your organisation"
        description="Tell us about your company and its admin. We then email you a link to set your password."
      />
      <RegisterForm onInviteSent={setSentTo} />
      <p className="text-muted-foreground">
        Already have an account? <TextLink href={LOGIN_PATHS.organisation}>Log in</TextLink>
      </p>
    </>
  );
}
