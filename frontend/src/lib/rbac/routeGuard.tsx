'use client';

import { usePathname, useRouter } from 'next/navigation';
import { useEffect, type ReactNode } from 'react';

import { RouteErrorFallback } from '@/components/routeErrorFallback';
import { useAuth } from '@/lib/auth/useAuth';

import { canAccess, type AccessRule } from './access';
import { findRouteRule, getLoginUrl, getNotAuthorizedUrl } from './routes';

type RouteGuardProps = {
  children: ReactNode;
  /** Extra conditions on top of the route's own rule, for a page that needs them. */
  rule?: AccessRule;
};

/**
 * Wraps a layout or page. Children render only once access is confirmed.
 * Signed out goes to login; signed in without access goes to the Not authorized page.
 */
export function RouteGuard({ children, rule }: RouteGuardProps) {
  const router = useRouter();
  const pathname = usePathname();
  const { session, isPending, error, retry } = useAuth();

  const routeRule = findRouteRule(pathname);
  const isAllowed = !!routeRule && canAccess(session, routeRule) && (!rule || canAccess(session, rule));
  const isSettled = !isPending && !error;

  useEffect(() => {
    if (!isSettled || isAllowed) return;
    // The query string is read here, not with useSearchParams, so guarded pages keep a static shell.
    const from = pathname + window.location.search;
    router.replace(session ? getNotAuthorizedUrl(pathname) : getLoginUrl(from));
  }, [isSettled, isAllowed, session, pathname, router]);

  if (error) return <RouteErrorFallback error={error} retry={retry} title="Couldn't check your access" />;
  if (!isAllowed) {
    return (
      <p role="status" className="p-8 text-center text-muted-foreground">
        Checking your access…
      </p>
    );
  }
  return children;
}
