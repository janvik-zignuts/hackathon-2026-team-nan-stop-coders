'use client';

import { ShieldAlertIcon } from 'lucide-react';
import Link from 'next/link';

import { Button } from '@/components/ui/button';
import { useAuth } from '@/lib/auth/useAuth';
import { hasRole } from '@/lib/rbac/access';
import { getAccountType, getRoleLabel } from '@/lib/rbac/roles';
import { findRouteRule, getHomePath, getLoginUrl } from '@/lib/rbac/routes';

import { LogoutButton } from './logoutButton';

type NotAuthorizedViewProps = {
  /** The path that was refused, already checked to be on this site. */
  from: string | null;
};

export function NotAuthorizedView({ from }: NotAuthorizedViewProps) {
  const { session, isPending } = useAuth();
  const homePath = session && getHomePath(session);
  // Only an organisation page can be opened up by an organisation admin.
  const canAskAdmin =
    !!session &&
    getAccountType(session) === 'organisation' &&
    !hasRole(session, 'organisation_admin') &&
    !!from &&
    findRouteRule(from)?.accountType === 'organisation';

  return (
    <main className="mx-auto flex min-h-dvh max-w-lg flex-col items-center justify-center gap-6 p-4 text-center">
      <ShieldAlertIcon aria-hidden className="size-10 text-destructive" />
      <div className="space-y-2">
        <h1>Not authorized</h1>
        <p className="text-muted-foreground">
          {session
            ? `You are signed in as ${session.user.name} (${getRoleLabel(session)}). This role cannot open ${from ?? 'that page'}.`
            : 'Your account cannot open that page.'}
        </p>
        {canAskAdmin && <p className="text-muted-foreground">If you need access, ask your organisation admin.</p>}
      </div>
      {isPending ? (
        <p role="status">Checking your account…</p>
      ) : (
        <div className="flex flex-wrap justify-center gap-3">
          {homePath && (
            <Button size="lg" nativeButton={false} render={<Link href={homePath} />}>
              Go to your workspace
            </Button>
          )}
          {session ? (
            // The login page sends signed-in users onward, so going back to it means logging out first.
            <LogoutButton accountType={getAccountType(session)} variant="outline" size="lg">
              Log out and return to login
            </LogoutButton>
          ) : (
            <Button size="lg" nativeButton={false} render={<Link href={getLoginUrl(from ?? '/')} />}>
              Return to login
            </Button>
          )}
        </div>
      )}
    </main>
  );
}
