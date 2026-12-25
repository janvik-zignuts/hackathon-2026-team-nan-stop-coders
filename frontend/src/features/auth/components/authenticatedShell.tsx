'use client';

import {
  BriefcaseIcon,
  Building2Icon,
  HouseIcon,
  LayersIcon,
  MessageCircleIcon,
  ScaleIcon,
  UsersIcon,
  type LucideIcon,
} from 'lucide-react';
import { usePathname } from 'next/navigation';
import type { ReactNode } from 'react';

import { AppShell } from '@/components/layout/appShell';
import { useAuth } from '@/lib/auth/useAuth';
import { getAccountType } from '@/lib/rbac/roles';
import { getNavItems, type NavHref } from '@/lib/rbac/routes';

import { useLogoutAction } from '../useLogoutAction';

const NAV_ICONS: Record<NavHref, LucideIcon> = {
  '/admin': HouseIcon,
  '/admin/organisations': Building2Icon,
  '/admin/users': UsersIcon,
  '/dashboard': HouseIcon,
  '/positions': BriefcaseIcon,
  '/candidates': UsersIcon,
  '/templates': LayersIcon,
  '/discussions': MessageCircleIcon,
  '/compare': ScaleIcon,
  '/organisation': Building2Icon,
};

type AuthenticatedShellProps = {
  children: ReactNode;
  /** Organisation accounts only: shown at the bottom of the side menu. */
  organisationStatus?: ReactNode;
  /** Organisation accounts only: a short version for the phone's top bar. */
  organisationBadge?: ReactNode;
};

/** The app shell filled with the signed-in user's details and the pages they can open. Use inside RouteGuard. */
export function AuthenticatedShell({ children, organisationStatus, organisationBadge }: AuthenticatedShellProps) {
  const pathname = usePathname();
  const { session } = useAuth();
  const accountType = session ? getAccountType(session) : 'organisation';
  const { logOut, isLoggingOut } = useLogoutAction(accountType);
  if (!session) return null;

  const navItems = getNavItems(session).map((item) => ({ ...item, icon: NAV_ICONS[item.href] }));
  // The deepest menu entry above this page, so /positions/new marks Positions.
  const currentHref = navItems
    .filter(({ href, alsoCovers }) =>
      [href, ...(alsoCovers ?? [])].some((path) => pathname === path || pathname.startsWith(`${path}/`)),
    )
    .sort((a, b) => b.href.length - a.href.length)[0]?.href;
  const isOrganisation = accountType === 'organisation';

  return (
    <AppShell
      context={session.organisation?.name ?? 'Platform administration'}
      navItems={navItems}
      currentHref={currentHref}
      tone={isOrganisation ? 'default' : 'primary'}
      sideStatus={isOrganisation && organisationStatus}
      topStatus={isOrganisation && organisationBadge}
      onLogout={logOut}
      isLoggingOut={isLoggingOut}
    >
      {children}
    </AppShell>
  );
}
