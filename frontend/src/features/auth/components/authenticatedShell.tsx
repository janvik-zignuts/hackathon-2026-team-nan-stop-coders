'use client';

import { usePathname } from 'next/navigation';
import type { ReactNode } from 'react';

import { AppShell } from '@/components/layout/appShell';
import { useAuth } from '@/lib/auth/useAuth';
import { getAccountType, getRoleLabel } from '@/lib/rbac/roles';
import { getNavItems } from '@/lib/rbac/routes';

import { LogoutButton } from './logoutButton';

/** The app shell filled with the signed-in user's details and the pages they can open. Use inside RouteGuard. */
export function AuthenticatedShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const { session } = useAuth();
  if (!session) return null;

  const navItems = getNavItems(session);
  // The deepest menu entry above this page, so /jobs/new marks Jobs.
  const currentHref = navItems
    .filter(({ href }) => pathname === href || pathname.startsWith(`${href}/`))
    .sort((a, b) => b.href.length - a.href.length)[0]?.href;

  return (
    <AppShell
      context={session.organisation?.name ?? 'Platform administration'}
      navItems={navItems}
      currentHref={currentHref}
      account={
        <div className="flex flex-wrap items-center gap-3">
          <p className="text-sm">
            {session.user.name}
            <span className="text-muted-foreground"> · {getRoleLabel(session)}</span>
          </p>
          <LogoutButton accountType={getAccountType(session)} variant="outline" />
        </div>
      }
    >
      {children}
    </AppShell>
  );
}
