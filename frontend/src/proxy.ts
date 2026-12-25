import { NextResponse, type NextRequest } from 'next/server';

import { SESSION_COOKIE } from '@/lib/auth/constants';
import { findRouteRule, getLoginUrl } from '@/lib/rbac/routes';

/**
 * Sends signed-out visitors to login before the page loads. A convenience, not a security check:
 * it only sees that a cookie exists. RouteGuard checks role and permissions, and the API decides access.
 */
export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  if (!findRouteRule(pathname) || request.cookies.has(SESSION_COOKIE)) return NextResponse.next();
  return NextResponse.redirect(new URL(getLoginUrl(pathname + search), request.url));
}

export const config = {
  matcher: ['/((?!api|_next/static|_next/image|favicon.ico).*)'],
};
