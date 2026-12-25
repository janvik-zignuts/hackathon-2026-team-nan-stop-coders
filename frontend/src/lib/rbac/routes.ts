import type { Session } from '@/lib/auth/types';

import { canAccess, type AccessRule } from './access';
import type { AccountType } from './roles';

export type RouteRule = AccessRule & {
  /** Covers this path and everything below it. The longest matching path wins. */
  path: string;
  /** Required here: it also decides which login page a signed-out visitor is sent to. */
  accountType: AccountType;
};

export const LOGIN_PATHS: Record<AccountType, string> = {
  super_admin: '/admin/login',
  organisation: '/login',
};

export const ACCOUNT_PATHS: Record<AccountType, string> = {
  super_admin: '/admin/account',
  organisation: '/account',
};

export const NOT_AUTHORIZED_PATH = '/not-authorized';

/**
 * Every protected route. A page inside a guarded layout with no rule here is refused,
 * so forgetting to add one cannot expose it.
 * Everything for the super admin lives under /admin. Only its login page, /admin/login, is public.
 * The super admin has no modules or permissions, so those rules check only the account type.
 */
export const ROUTE_RULES: readonly RouteRule[] = [
  { path: '/admin', accountType: 'super_admin' },
  { path: '/admin/organisations', accountType: 'super_admin' },
  { path: '/admin/users', accountType: 'super_admin' },
  // The account pages are reached from the name in the sidebar, so they are not in the menu.
  { path: '/admin/account', accountType: 'super_admin' },

  { path: '/account', accountType: 'organisation' },
  { path: '/dashboard', accountType: 'organisation', module: 'dashboard' },
  { path: '/jobs', accountType: 'organisation', module: 'campaigns' },
  { path: '/jobs/new', accountType: 'organisation', permissions: ['campaigns.create'] },
  { path: '/candidates', accountType: 'organisation', module: 'candidates' },
  { path: '/reports', accountType: 'organisation', module: 'reports' },
  { path: '/users', accountType: 'organisation', permissions: ['team.read'] },
  { path: '/settings', accountType: 'organisation', permissions: ['settings.read'] },
];

/** Shown in this order, after removing the ones the user cannot open. */
const NAV_ITEMS = [
  { href: '/admin', label: 'Overview' },
  { href: '/admin/organisations', label: 'Organisations' },
  { href: '/admin/users', label: 'Users' },
  { href: '/dashboard', label: 'Dashboard' },
  { href: '/jobs', label: 'Jobs' },
  { href: '/candidates', label: 'Candidates' },
  { href: '/reports', label: 'Reports' },
  { href: '/users', label: 'Users' },
  { href: '/settings', label: 'Settings' },
] as const;

const covers = (rulePath: string, pathname: string) => pathname === rulePath || pathname.startsWith(`${rulePath}/`);

/** The rule that protects a path, or undefined for a public one. */
export function findRouteRule(pathname: string): RouteRule | undefined {
  // /admin/login is below the protected /admin. Without this it would redirect to itself forever.
  if (Object.values(LOGIN_PATHS).includes(pathname)) return undefined;
  return ROUTE_RULES.filter((rule) => covers(rule.path, pathname)).sort((a, b) => b.path.length - a.path.length)[0];
}

export function canAccessPath(session: Session | null, pathname: string): boolean {
  const rule = findRouteRule(pathname);
  return !!rule && canAccess(session, rule);
}

export const getNavItems = (session: Session | null) => NAV_ITEMS.filter((item) => canAccessPath(session, item.href));

/** The first page this user can open, or null when their role has no page at all. */
export const getHomePath = (session: Session): string | null => getNavItems(session)[0]?.href ?? null;

/** Login page for a protected path, keeping the way back. */
export function getLoginUrl(from: string): string {
  const accountType = findRouteRule(from.split('?')[0])?.accountType ?? 'organisation';
  return `${LOGIN_PATHS[accountType]}?${new URLSearchParams({ next: from })}`;
}

export const getNotAuthorizedUrl = (from: string) => `${NOT_AUTHORIZED_PATH}?${new URLSearchParams({ from })}`;
