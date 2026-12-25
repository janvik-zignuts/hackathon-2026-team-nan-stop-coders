'use client';

import { MailOpenIcon } from 'lucide-react';
import { useState } from 'react';

import { Note } from '@/components/note';
import { TextLink } from '@/components/textLink';
import { plural } from '@/lib/plural';
import { LOGIN_PATHS } from '@/lib/rbac/routes';

import { useFreeCredits } from '../api/hooks/useFreeCredits';
import { AuthHeader } from './authHeader';
import { AuthStatus } from './authStatus';
import { RegisterForm } from './registerForm';

/** The registration form. Once it is accepted, the person sets a password from the link in their email. */
export function RegisterSection() {
  const [sentTo, setSentTo] = useState<string | null>(null);
  // Only adds the number: the note is right without it, while it loads and when it cannot be read.
  const { data: freeCredits } = useFreeCredits();

  if (sentTo) {
    return (
      <AuthStatus
        icon={<MailOpenIcon />}
        title="Check your email"
        description={`Your organisation is registered. We sent an invite link to ${sentTo}. Open it to set your password and get your free credits.`}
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
      <Note>
        You start with {freeCredits ? plural(freeCredits, 'free credit') : 'free credits'}. 1 credit is 1 interview.
        When they are used, you can buy more.
      </Note>
      <RegisterForm onInviteSent={setSentTo} />
      <p className="text-muted-foreground">
        Already have an account? <TextLink href={LOGIN_PATHS.organisation}>Log in</TextLink>
      </p>
    </>
  );
}
