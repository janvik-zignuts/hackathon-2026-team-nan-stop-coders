import type { NavIconName } from '@/components/layout/navIcon';
import type { NavHref } from '@/lib/rbac/routes';

/** The icon of each menu entry. A new entry in `lib/rbac/routes.ts` needs one here, or the type check fails. */
export const NAV_ICONS: Record<NavHref, NavIconName> = {
  '/admin': 'dashboard',
  '/admin/organisations': 'building',
  '/admin/users': 'users',
  '/admin/plans': 'layers',
  '/admin/payments': 'chart',
  '/admin/interviewers': 'userCog',
  '/admin/topics': 'message',
  '/admin/activity': 'settings',
  '/dashboard': 'house',
  '/openings': 'briefcase',
  '/campaigns': 'megaphone',
  '/candidates': 'users',
  '/templates': 'layers',
  '/discussions': 'message',
  '/compare': 'scale',
  '/organisation': 'building',
};
