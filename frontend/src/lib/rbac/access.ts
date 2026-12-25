import type { Session } from '@/lib/auth/types';

import type { Module, Permission } from './permissions';
import type { AccountType, Role } from './roles';

/** Every condition that is set must pass. */
export type AccessRule = {
  accountType?: AccountType;
  /** Any one of these roles. */
  roles?: readonly Role[];
  /** At least one permission in this module. */
  module?: Module;
  /** All of these permissions. */
  permissions?: readonly Permission[];
};

export const hasPermission = (session: Session | null, permission: Permission) =>
  !!session?.permissions.includes(permission);

export const hasModuleAccess = (session: Session | null, module: Module) =>
  !!session?.permissions.some((permission) => permission.startsWith(`${module}:`));

export const hasRole = (session: Session | null, ...roles: readonly Role[]) =>
  !!session && roles.includes(session.role);

/** The one access decision. Guards, hooks and navigation all use it. */
export function canAccess(session: Session | null, rule: AccessRule): boolean {
  if (!session) return false;
  if (rule.accountType && rule.accountType !== session.account_type) return false;
  if (rule.roles && !hasRole(session, ...rule.roles)) return false;
  if (rule.module && !hasModuleAccess(session, rule.module)) return false;
  return (rule.permissions ?? []).every((permission) => hasPermission(session, permission));
}
