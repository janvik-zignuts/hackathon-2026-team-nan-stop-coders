import type { NavIconName } from '@/components/layout/navIcon';
import type { getNavItems } from '@/lib/rbac/routes';

type NavHref = ReturnType<typeof getNavItems>[number]['href'];

/** The icon of each menu entry. A new entry in `lib/rbac/routes.ts` needs one here, or the type check fails. */
export const NAV_ICONS: Record<NavHref, NavIconName> = {
  '/admin': 'dashboard',
  '/admin/organisations': 'building',
  '/admin/users': 'users',
  '/dashboard': 'house',
  '/jobs': 'briefcase',
  '/candidates': 'users',
  '/reports': 'chart',
  '/users': 'userCog',
  '/settings': 'settings',
};
