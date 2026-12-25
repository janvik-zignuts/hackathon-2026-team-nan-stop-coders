'use client';

import { useState } from 'react';

import { TextLink } from '@/components/textLink';
import { Button } from '@/components/ui/button';
import { LOGIN_PATHS } from '@/lib/rbac/routes';

import type { OrganisationRegistered } from '../types';
import { AuthHeader } from './authHeader';
import { RegisterForm } from './registerForm';

/**
 * The link opens on this site, whatever address the API was configured with. The token stays after the `#`.
 */
const toLocalPath = (link: string) => {
  const { pathname, hash } = new URL(link, window.location.origin);
  return pathname + hash;
};

/** The registration form. Once it is accepted, the person goes straight on to set a password. */
export function RegisterSection() {
  const [passwordPath, setPasswordPath] = useState<string | null>(null);

  const openPasswordPage = ({ set_password_link }: OrganisationRegistered) => {
    const path = toLocalPath(set_password_link);
    setPasswordPath(path);
    // A full navigation: the join page reads its token from the address when it loads.
    window.location.assign(path);
  };

  if (passwordPath) {
    return (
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
    );
  }

  return (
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
  );
}
