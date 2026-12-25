'use client';

import { CircleCheckIcon, UnlinkIcon } from 'lucide-react';
import Link from 'next/link';
import { useState } from 'react';

import { Note } from '@/components/note';
import { TextLink } from '@/components/textLink';
import { Button } from '@/components/ui/button';
import { useAuth } from '@/lib/auth/useAuth';
import { useHashParam } from '@/lib/hooks/useHashParam';
import { LOGIN_PATHS } from '@/lib/rbac/routes';

import { AuthHeader } from './authHeader';
import { AuthStatus } from './authStatus';
import { ResetPasswordForm } from './resetPasswordForm';

/** Reads the token from the address (`/reset-password#token=…`). */
export function ResetPasswordSection({ hasSessionCookie }: { hasSessionCookie: boolean }) {
  const token = useHashParam('token');
  // Not known until the page runs in the browser.
  if (token === undefined) return null;
  if (!token) return <LinkRefused />;
  // The key starts over when another link is opened in the same tab.
  return <ResetPassword key={token} token={token} hasSessionCookie={hasSessionCookie} />;
}

function ResetPassword({ token, hasSessionCookie }: { token: string; hasSessionCookie: boolean }) {
  // Checked only when a session cookie exists, so a signed-out visitor never sees a 401 from it.
  const { session } = useAuth({ enabled: hasSessionCookie });
  const [result, setResult] = useState<'saved' | 'refused' | null>(null);

  if (result === 'refused') return <LinkRefused />;
  if (result === 'saved') return <PasswordSaved />;

  return (
    <>
      <AuthHeader title="Choose a new password" />
      {session && (
        <div role="status">
          <Note>
            You are signed in as {session.user.name} ({session.user.email}). Saving a new password logs you out on this
            browser.
          </Note>
        </div>
      )}
      <ResetPasswordForm token={token} onSaved={() => setResult('saved')} onLinkRefused={() => setResult('refused')} />
    </>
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
      <p className="text-muted-foreground">
        Super admin? <TextLink href={LOGIN_PATHS.super_admin}>Log in here</TextLink>
      </p>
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
