'use client';

import { usePathname } from 'next/navigation';
import type { ReactNode } from 'react';

import { AppShell } from '@/components/layout/appShell';
import { useAuth } from '@/lib/auth/useAuth';
import { getAccountType, getRoleLabel } from '@/lib/rbac/roles';
import { getNavItems } from '@/lib/rbac/routes';

import { NAV_ICONS } from './navIcons';
import { SidebarAccount } from './sidebarAccount';

type AuthenticatedShellProps = {
  children: ReactNode;
  /** Organisation accounts only: shown above the account in the sidebar. */
  organisationStatus?: ReactNode;
  /** Organisation accounts only: a short version for the phone's top bar. */
  organisationBadge?: ReactNode;
};

/** The app shell filled with the signed-in user's details and the pages they can open. Use inside RouteGuard. */
export function AuthenticatedShell({ children, organisationStatus, organisationBadge }: AuthenticatedShellProps) {
  const pathname = usePathname();
  const { session } = useAuth();
  if (!session) return null;

  const navItems = getNavItems(session);
  // The deepest menu entry above this page, so /positions/new marks Positions.
  const currentHref = navItems
    .filter(({ href, alsoCovers }) =>
      [href, ...(alsoCovers ?? [])].some((path) => pathname === path || pathname.startsWith(`${path}/`)),
    )
    .sort((a, b) => b.href.length - a.href.length)[0]?.href;

  // A platform admin has no organisation, and the role then stands in its place.
  const role = getRoleLabel(session);
  const context = session.organisation?.name ?? role;
  const accountType = getAccountType(session);
  const isOrganisation = accountType === 'organisation';

  return (
    <AppShell
      context={context}
      navItems={navItems.map((item) => ({ ...item, icon: NAV_ICONS[item.href] }))}
      currentHref={currentHref}
      account={
        <>
          {isOrganisation && organisationStatus && (
            <div className="px-1 pb-2 group-data-[collapsible=icon]:sr-only">{organisationStatus}</div>
          )}
          <SidebarAccount
            name={session.user.name}
            email={session.user.email}
            role={role === context ? undefined : role}
            accountType={accountType}
          />
        </>
      }
      topStatus={isOrganisation && organisationBadge}
      hasEntrances={isOrganisation}
    >
      {children}
    </AppShell>
  );
}
