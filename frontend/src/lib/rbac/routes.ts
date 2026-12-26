import type { Session } from '@/lib/auth/types';

import { canAccess, type AccessRule } from './access';
import { isHiddenPage } from './hiddenPages';
import type { AccountType } from './roles';

export type RouteRule = AccessRule & {
  /** Covers this path and everything below it. The longest matching path wins. */
  path: string;
  /** Required here: it also decides which login page a signed-out visitor is sent to. */
  accountType: AccountType;
  /** Stays open to an organisation that has no credits left. Every other organisation page is locked then. */
  worksWithoutCredits?: boolean;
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
  { path: '/admin/plans', accountType: 'super_admin' },
  { path: '/admin/subscriptions', accountType: 'super_admin' },
  { path: '/admin/invoices', accountType: 'super_admin' },
  { path: '/admin/transactions', accountType: 'super_admin' },
  { path: '/admin/interviewers', accountType: 'super_admin' },
  { path: '/admin/topics', accountType: 'super_admin' },
  { path: '/admin/activity', accountType: 'super_admin' },
  // The account pages are reached from the name in the sidebar, so they are not in the menu.
  { path: '/admin/account', accountType: 'super_admin' },

  { path: '/account', accountType: 'organisation', worksWithoutCredits: true },
  { path: '/dashboard', accountType: 'organisation', module: 'dashboard' },
  // Interviewers have only `candidates.review`. The API shows them the campaigns they are assigned to.
  { path: '/campaigns', accountType: 'organisation', anyPermission: ['campaigns.read', 'candidates.review'] },
  { path: '/campaigns/new', accountType: 'organisation', permissions: ['campaigns.create'] },
  {
    path: '/campaigns/candidates',
    accountType: 'organisation',
    module: 'candidates',
    permissions: ['candidates.read'],
  },
  { path: '/campaigns/messages', accountType: 'organisation', permissions: ['candidates.read'] },
  // The page itself shows it only to the owner, who is the only one the API answers.
  { path: '/campaigns/deletion-requests', accountType: 'organisation', permissions: ['candidates.read'] },
  { path: '/openings', accountType: 'organisation', module: 'campaigns' },
  // This same page creates an opening or edits one (?id=), so it needs module access only here: it
  // adds campaigns.create or campaigns.update itself, depending on which one it is.
  { path: '/openings/new', accountType: 'organisation', module: 'campaigns' },
  // Pages below a candidate have the ID in the middle, so the edit page adds its permission itself.
  { path: '/candidates', accountType: 'organisation', module: 'candidates', permissions: ['candidates.read'] },
  { path: '/candidates/new', accountType: 'organisation', permissions: ['candidates.create'] },
  // The API's own rule for a report. Interviewers have only `candidates.review`, and no reports module.
  { path: '/reports', accountType: 'organisation', anyPermission: ['candidates.read', 'candidates.review'] },
  { path: '/compare', accountType: 'organisation', permissions: ['candidates.read'] },
  { path: '/team', accountType: 'organisation', permissions: ['team.read'] },
  // Shown as "Payments". The API answers only the owner, and its emails link to this address.
  { path: '/billing', accountType: 'organisation', ownerOnly: true, worksWithoutCredits: true },
];

/** The list of every report. Interviewers open only the reports of their own campaigns, so it is not for them. */
export const REPORT_LIST_RULE = { module: 'reports', permissions: ['candidates.read'] } as const satisfies AccessRule;

/** Shown in this order, after removing the ones the user cannot open. */
const NAV_ITEMS = [
  { href: '/admin', label: 'Dashboard' },
  { href: '/admin/organisations', label: 'Organisations', group: 'Organisation management' },
  { href: '/admin/subscriptions', label: 'Subscriptions', group: 'Organisation management' },
  { href: '/admin/invoices', label: 'Invoices', group: 'Organisation management' },
  { href: '/admin/transactions', label: 'Transaction history', group: 'Organisation management' },
  { href: '/admin/users', label: 'Users' },
  { href: '/admin/plans', label: 'Pricing and plans' },
  { href: '/admin/interviewers', label: 'Interviewers' },
  { href: '/admin/topics', label: 'Topics' },
  { href: '/admin/activity', label: 'Activity' },
  { href: '/dashboard', label: 'Dashboard' },
  { href: '/openings', label: 'Openings' },
  { href: '/campaigns', label: 'Campaigns' },
  { href: '/candidates', label: 'Candidates' },
  { href: '/reports', label: 'Reports', alsoCovers: ['/compare'], rule: REPORT_LIST_RULE },
  { href: '/team', label: 'Team & roles' },
  { href: '/billing', label: 'Payments' },
] as const satisfies readonly NavItem[];

export type NavGroup = 'Organisation management';

type NavItem = {
  href: string;
  label: string;
  /** Entries of one group follow each other, and show together under its name. */
  group?: NavGroup;
  /** Pages without a menu entry of their own that belong under this one. */
  alsoCovers?: readonly string[];
  /** On top of the route's own rule, when the page needs more than the pages below it. */
  rule?: AccessRule;
};

export type NavHref = (typeof NAV_ITEMS)[number]['href'];

const covers = (rulePath: string, pathname: string) => pathname === rulePath || pathname.startsWith(`${rulePath}/`);

/** The rule that protects a path, or undefined for a public one. */
export function findRouteRule(pathname: string): RouteRule | undefined {
  // /admin/login is below the protected /admin. Without this it would redirect to itself forever.
  if (Object.values(LOGIN_PATHS).includes(pathname)) return undefined;
  return ROUTE_RULES.filter((rule) => covers(rule.path, pathname)).sort((a, b) => b.path.length - a.path.length)[0];
}

/** Whether this page is locked while the organisation has no credits. */
export function needsCredits(pathname: string): boolean {
  const rule = findRouteRule(pathname);
  return rule?.accountType === 'organisation' && !rule.worksWithoutCredits;
}

export function canAccessPath(session: Session | null, pathname: string): boolean {
  const rule = findRouteRule(pathname);
  return !!rule && canAccess(session, rule);
}

export const getNavItems = (session: Session | null): (NavItem & { href: NavHref })[] =>
  NAV_ITEMS.filter(
    ({ href, rule }: NavItem) =>
      !isHiddenPage(href) && canAccessPath(session, href) && (!rule || canAccess(session, rule)),
  );

/** The first page this user can open, or null when their role has no page at all. */
export const getHomePath = (session: Session): string | null => getNavItems(session)[0]?.href ?? null;

/** Login page for a protected path, keeping the way back. */
export function getLoginUrl(from: string): string {
  const accountType = findRouteRule(from.split('?')[0])?.accountType ?? 'organisation';
  return `${LOGIN_PATHS[accountType]}?${new URLSearchParams({ next: from })}`;
}

export const getNotAuthorizedUrl = (from: string) => `${NOT_AUTHORIZED_PATH}?${new URLSearchParams({ from })}`;
