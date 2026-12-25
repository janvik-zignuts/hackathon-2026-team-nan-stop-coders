'use client';

import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { useEffect, useState, type ReactNode } from 'react';

import { BrandLoader } from '@/components/brandLoader';
import { useAuth } from '@/lib/auth/useAuth';
import { safeReturnPath } from '@/lib/auth/safeReturnPath';

import { canAccessPath, getHomePath, getNotAuthorizedUrl, LOGIN_PATHS } from './routes';

/**
 * Wraps the login pages. A signed-in user is sent on, which is also what redirects after a login:
 * to `?next=` when they may open it, otherwise to the first page their role allows.
 * The session is checked only when the browser holds a session cookie, so a signed-out visitor sees the
 * form at once, without a 401. A cookie that is no longer valid ends at the form too, not in a redirect loop.
 * One exception: both login pages share the browser's session, so a super admin who opens the organisation
 * login while already signed in is told so instead of being sent on. A super admin who logs in there is
 * sent on to the admin pages like anyone else.
 */
type GuestGuardProps = {
  children: ReactNode;
  hasSessionCookie: boolean;
  /** Shown on the organisation login page to a signed-in super admin. */
  superAdminNotice: ReactNode;
};

export function GuestGuard({ children, hasSessionCookie, superAdminNotice }: GuestGuardProps) {
  const pathname = usePathname();
  const router = useRouter();
  const next = safeReturnPath(useSearchParams().get('next'));
  const { session, isPending, error } = useAuth({ enabled: hasSessionCookie });
  // A query that is switched off stays pending, so the cookie is part of the condition.
  const isChecking = hasSessionCookie && isPending && !error;

  // Tells a login made here from a session that was there on arrival. Once true, it stays true.
  const [wasSignedOut, setWasSignedOut] = useState(!hasSessionCookie);
  if (!wasSignedOut && !session && !isChecking) setWasSignedOut(true);

  const isWrongPortal = !wasSignedOut && pathname === LOGIN_PATHS.organisation && !!session?.user.is_platform_admin;

  useEffect(() => {
    if (!session || isWrongPortal) return;
    const canOpenNext = next && canAccessPath(session, next.split('?')[0]);
    router.replace(canOpenNext ? next : (getHomePath(session) ?? getNotAuthorizedUrl('/')));
  }, [session, isWrongPortal, next, router]);

  if (isWrongPortal) return superAdminNotice;
  if (session) {
    return <BrandLoader message="Opening your workspace…" />;
  }
  if (isChecking) {
    return <BrandLoader message="Checking your access…" />;
  }
  return children;
}
