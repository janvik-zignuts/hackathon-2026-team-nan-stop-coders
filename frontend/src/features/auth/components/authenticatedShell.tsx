'use client';

import { usePathname } from 'next/navigation';
import type { ReactNode } from 'react';

import { AppShell } from '@/components/layout/appShell';
import { useAuth } from '@/lib/auth/useAuth';
import { getParentPage } from '@/lib/navigation/getParentPage';
import { getAccountType, getRoleLabel } from '@/lib/rbac/roles';
import { getNavItems, needsCredits } from '@/lib/rbac/routes';
import { useCreditLock } from '@/lib/rbac/useCreditLock';

import { HeaderAccount } from './headerAccount';
import { NAV_GROUP_ICONS, NAV_ICONS } from './navIcons';

/** The app shell filled with the signed-in user's details and the pages they can open. Use inside RouteGuard. */
export function AuthenticatedShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const { session } = useAuth();
  const { lockedHref } = useCreditLock();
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

  return (
    <AppShell
      navItems={navItems.map(({ href, label, group }) => ({
        href,
        label,
        icon: NAV_ICONS[href],
        group: group && { label: group, icon: NAV_GROUP_ICONS[group] },
        lock: lockedHref && needsCredits(href) ? { href: lockedHref, hint: 'Purchase credits' } : undefined,
      }))}
      currentHref={currentHref}
      parentPage={getParentPage(pathname)}
      account={
        <HeaderAccount
          name={session.user.name}
          email={session.user.email}
          organisationName={session.organisation?.name}
          role={role}
          accountType={accountType}
        />
      }
      hasEntrances={accountType === 'organisation'}
    >
      {children}
    </AppShell>
  );
}
