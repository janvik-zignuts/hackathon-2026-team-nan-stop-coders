'use client';

import { CircleCheckIcon, UnlinkIcon } from 'lucide-react';
import Link from 'next/link';
import { useState } from 'react';

import { BackButton } from '@/components/layout/backButton';
import { Note } from '@/components/note';
import { Button } from '@/components/ui/button';
import { useAuth } from '@/lib/auth/useAuth';
import { useHashParam } from '@/lib/hooks/useHashParam';
import { LOGIN_PATHS } from '@/lib/rbac/routes';

import { BACK_TO_HOME } from '../paths';
import { AuthHeader } from './authHeader';
import { AuthLayout } from './authLayout';
import { AuthStatus } from './authStatus';
import { ResetPasswordForm } from './resetPasswordForm';

/** Reads the token from the address (`/reset-password#token=…`). */
export function ResetPasswordSection() {
  const token = useHashParam('token');
  const { session } = useAuth();
  // Kept with its token, so that it starts over when another link is opened in the same tab.
  const [outcome, setOutcome] = useState<{ token: string; result: 'saved' | 'refused' } | null>(null);
  const result = outcome && outcome.token === token ? outcome.result : null;
  const isFormShown = !!token && !result;
  // A signed-in person would be sent on from the login page, so their way back is home.
  const back = session ? BACK_TO_HOME : { href: LOGIN_PATHS.organisation, label: 'Back to log in' };

  return (
    <AuthLayout
      headline="Back to your account in a minute"
      text="We send a link to your work email. Nobody at Verviq AI can see your password."
      back={isFormShown ? <BackButton {...back} /> : undefined}
    >
      {/* The token is not known until the page runs in the browser. */}
      {token === undefined ? null : result === 'saved' ? (
        <PasswordSaved />
      ) : !token || result === 'refused' ? (
        <LinkRefused />
      ) : (
        <>
          <AuthHeader title="Choose a new password" />
          {session && (
            <div role="status">
              <Note>
                You are signed in as {session.user.name} ({session.user.email}). Saving a new password logs you out on
                this browser.
              </Note>
            </div>
          )}
          <ResetPasswordForm
            key={token}
            token={token}
            onSaved={() => setOutcome({ token, result: 'saved' })}
            onLinkRefused={() => setOutcome({ token, result: 'refused' })}
          />
        </>
      )}
    </AuthLayout>
  );
}

function PasswordSaved() {
  return (
    <AuthStatus
      icon={<CircleCheckIcon />}
      title="Your password was changed"
      description="You were logged out on every device. Log in with your work email and the new password."
    >
      {/* A plain link: a full page load, so that nothing of an earlier login stays in memory. */}
      <Button nativeButton={false} render={<a href={LOGIN_PATHS.organisation} />}>
        Log in
      </Button>
    </AuthStatus>
  );
}

function LinkRefused() {
  return (
    <AuthStatus
      icon={<UnlinkIcon />}
      title="This link does not work"
      description="It may be incomplete, already used, replaced by a newer one or older than 30 minutes. If you just saved a new password, log in with it."
    >
      <div className="flex flex-wrap justify-center gap-3">
        <Button nativeButton={false} render={<Link href="/forgot-password" />}>
          Ask for a new link
        </Button>
        <Button variant="outline" nativeButton={false} render={<Link href={LOGIN_PATHS.organisation} />}>
          Go to log in
        </Button>
      </div>
    </AuthStatus>
  );
}
