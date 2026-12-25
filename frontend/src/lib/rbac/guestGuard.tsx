'use client';

import { useRouter, useSearchParams } from 'next/navigation';
import { useEffect, type ReactNode } from 'react';

import { useAuth } from '@/lib/auth/useAuth';
import { safeReturnPath } from '@/lib/auth/safeReturnPath';

import { canAccessPath, getHomePath, getNotAuthorizedUrl } from './routes';

/**
 * Wraps the login pages. A signed-in user is sent on, which is also what redirects after a login:
 * to `?next=` when they may open it, otherwise to the first page their role allows.
 * Does not check the session itself (`enabled: false`): a login page is where a signed-out visitor
 * lands, so checking here only produced a 401 (and a pointless refresh attempt) on every visit.
 * It still reacts the moment a login stores a session, or an earlier RouteGuard already checked one.
 */
export function GuestGuard({ children }: { children: ReactNode }) {
  const router = useRouter();
  const next = safeReturnPath(useSearchParams().get('next'));
  const { session } = useAuth({ enabled: false });

  useEffect(() => {
    if (!session) return;
    const canOpenNext = next && canAccessPath(session, next.split('?')[0]);
    router.replace(canOpenNext ? next : (getHomePath(session) ?? getNotAuthorizedUrl('/')));
  }, [session, next, router]);

  if (session) {
    return (
      <p role="status" className="p-8 text-center text-muted-foreground">
        Opening your workspace…
      </p>
    );
  }
  return children;
}
