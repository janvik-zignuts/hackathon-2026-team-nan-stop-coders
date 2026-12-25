import type { NavIconName } from '@/components/layout/navIcon';
import type { NavGroup, NavHref } from '@/lib/rbac/routes';

/** The icon of each menu entry. A new entry in `lib/rbac/routes.ts` needs one here, or the type check fails. */
export const NAV_ICONS: Record<NavHref, NavIconName> = {
  '/admin': 'dashboard',
  '/admin/organisations': 'building',
  '/admin/users': 'users',
  '/admin/plans': 'layers',
  '/admin/subscriptions': 'repeat',
  '/admin/invoices': 'file',
  '/admin/transactions': 'card',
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

export const NAV_GROUP_ICONS: Record<NavGroup, NavIconName> = {
  'Organisation management': 'briefcase',
};
