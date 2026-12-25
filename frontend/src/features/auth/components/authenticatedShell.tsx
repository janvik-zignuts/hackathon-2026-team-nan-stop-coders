'use client';

import { usePathname } from 'next/navigation';
import type { ReactNode } from 'react';

import { AppShell } from '@/components/layout/appShell';
import { useAuth } from '@/lib/auth/useAuth';
import { getParentPage } from '@/lib/navigation/getParentPage';
import { getAccountType, getRoleLabel } from '@/lib/rbac/roles';
import { getNavItems } from '@/lib/rbac/routes';

import { HeaderAccount } from './headerAccount';
import { NAV_ICONS } from './navIcons';

type AuthenticatedShellProps = {
  children: ReactNode;
  /** Organisation accounts only: shown at the bottom of the sidebar. */
  organisationStatus?: ReactNode;
  /** Organisation accounts only: a short version for the header on phones. */
  organisationBadge?: ReactNode;
};

/** The app shell filled with the signed-in user's details and the pages they can open. Use inside RouteGuard. */
export function AuthenticatedShell({ children, organisationStatus, organisationBadge }: AuthenticatedShellProps) {
  const pathname = usePathname();
  const { session } = useAuth();
  if (!session) return null;

  const navItems = getNavItems(session);
  // The deepest menu entry above this page, so /openings/new marks Openings.
  const currentHref = navItems
    .filter(({ href, alsoCovers }) =>
      [href, ...(alsoCovers ?? [])].some((path) => pathname === path || pathname.startsWith(`${path}/`)),
    )
    .sort((a, b) => b.href.length - a.href.length)[0]?.href;

  // A platform admin has no organisation, and the header then shows the role alone.
  const role = getRoleLabel(session);
  const accountType = getAccountType(session);
  const isOrganisation = accountType === 'organisation';

  return (
    <AppShell
      navItems={navItems.map((item) => ({ ...item, icon: NAV_ICONS[item.href] }))}
      currentHref={currentHref}
      parentPage={getParentPage(pathname)}
      sidebarFooter={
        isOrganisation &&
        organisationStatus && <div className="px-1 group-data-[collapsible=icon]:sr-only">{organisationStatus}</div>
      }
      account={
        <HeaderAccount
          name={session.user.name}
          email={session.user.email}
          organisationName={session.organisation?.name}
          role={role}
          accountType={accountType}
        />
      }
      topStatus={isOrganisation && organisationBadge}
      hasEntrances={isOrganisation}
    >
      {children}
    </AppShell>
  );
}
