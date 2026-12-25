'use client';

import { useRouter, useSearchParams } from 'next/navigation';
import { useEffect, type ReactNode } from 'react';

import { BrandLoader } from '@/components/brandLoader';
import { useAuth } from '@/lib/auth/useAuth';
import { safeReturnPath } from '@/lib/auth/safeReturnPath';

import { canAccessPath, getHomePath, getNotAuthorizedUrl } from './routes';

/**
 * Wraps the login pages. A signed-in user is sent on, which is also what redirects after a login:
 * to `?next=` when they may open it, otherwise to the first page their role allows.
 * The session is checked only when the browser holds a session cookie, so a signed-out visitor sees the
 * form at once, without a 401. A cookie that is no longer valid ends at the form too, not in a redirect loop.
 */
export function GuestGuard({ children, hasSessionCookie }: { children: ReactNode; hasSessionCookie: boolean }) {
  const router = useRouter();
  const next = safeReturnPath(useSearchParams().get('next'));
  const { session, isPending, error } = useAuth({ enabled: hasSessionCookie });
  // A query that is switched off stays pending, so the cookie is part of the condition.
  const isChecking = hasSessionCookie && isPending && !error;

  useEffect(() => {
    if (!session) return;
    const canOpenNext = next && canAccessPath(session, next.split('?')[0]);
    router.replace(canOpenNext ? next : (getHomePath(session) ?? getNotAuthorizedUrl('/')));
  }, [session, next, router]);

  if (session) {
    return <BrandLoader message="Opening your workspace…" />;
  }
  if (isChecking) {
    return <BrandLoader message="Checking your access…" />;
  }
  return children;
}
