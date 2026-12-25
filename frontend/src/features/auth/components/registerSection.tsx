'use client';

import { useState } from 'react';

import { BackButton } from '@/components/layout/backButton';
import { TextLink } from '@/components/textLink';
import { Button } from '@/components/ui/button';
import { LOGIN_PATHS } from '@/lib/rbac/routes';

import { BACK_TO_HOME } from '../paths';
import type { OrganisationRegistered } from '../types';
import { AuthHeader } from './authHeader';
import { AuthLayout } from './authLayout';
import { RegisterForm } from './registerForm';

/**
 * The link opens on this site, whatever address the API was configured with. The token stays after the `#`.
 */
const toLocalPath = (link: string) => {
  const { pathname, hash } = new URL(link, window.location.origin);
  return pathname + hash;
};

/** The registration page. Once it is accepted, the person goes straight on to set a password. */
export function RegisterSection() {
  const [passwordPath, setPasswordPath] = useState<string | null>(null);

  const openPasswordPage = ({ set_password_link }: OrganisationRegistered) => {
    const path = toLocalPath(set_password_link);
    setPasswordPath(path);
    // A full navigation: the join page reads its token from the address when it loads.
    window.location.assign(path);
  };

  return (
    <AuthLayout
      headline="Fair interviews, with a reason for every score"
      text="Three AI interviewers ask. You read the evidence and decide."
      wide
      // No way back once registered: the next step is the password.
      back={passwordPath ? undefined : <BackButton {...BACK_TO_HOME} />}
    >
      {passwordPath ? (
        <>
          <AuthHeader
            hasFocus
            title="Your organisation is registered"
            description="Opening the page where you set your password…"
          />
          {/* A plain link, in case the page does not open by itself. */}
          <Button nativeButton={false} render={<a href={passwordPath} />}>
            Set your password
          </Button>
        </>
      ) : (
        <>
          <AuthHeader
            title="Register your organisation"
            description="Tell us about your company and its admin. You set your password in the next step."
          />
          <RegisterForm onSuccess={openPasswordPage} />
          <p className="text-muted-foreground">
            Already have an account? <TextLink href={LOGIN_PATHS.organisation}>Log in</TextLink>
          </p>
        </>
      )}
    </AuthLayout>
  );
}
