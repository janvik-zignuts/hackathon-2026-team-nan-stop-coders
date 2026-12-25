'use client';

import Link from 'next/link';
import { useState } from 'react';

import { TextLink } from '@/components/textLink';
import { Button } from '@/components/ui/button';
import { LOGIN_PATHS } from '@/lib/rbac/routes';

import type { RegisterInput } from '../schema';
import { AuthHeader } from './authHeader';
import { RegisterForm } from './registerForm';

/** The registration form, and the confirmation that takes its place. */
export function RegisterSection() {
  const [sent, setSent] = useState<Pick<RegisterInput, 'organisation_name' | 'email'> | null>(null);

  if (sent) {
    return (
      <>
        <AuthHeader
          hasFocus
          badge="Waiting for approval"
          title="Your request was sent"
          description={`We will review ${sent.organisation_name}. After approval, log in with ${sent.email} and the password you chose.`}
        />
        <Button variant="outline" nativeButton={false} render={<Link href={LOGIN_PATHS.organisation} />}>
          Back to log in
        </Button>
      </>
    );
  }

  return (
    <>
      <AuthHeader
        title="Register your organisation"
        description="We review every request before the first log in. It takes about a minute to send one."
      />
      <RegisterForm onSuccess={({ organisation_name, email }) => setSent({ organisation_name, email })} />
      <p className="text-muted-foreground">
        Already have an account? <TextLink href={LOGIN_PATHS.organisation}>Log in</TextLink>
      </p>
    </>
  );
}
