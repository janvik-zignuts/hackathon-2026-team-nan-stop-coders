import type { Session } from '@/lib/auth/types';

import type { Module, Permission } from './permissions';
import { getAccountType, type AccountType, type RoleCode } from './roles';

/** Every condition that is set must pass. */
export type AccessRule = {
  accountType?: AccountType;
  /** Only the owner of the organisation. Ownership is not a role, so no permission stands for it. */
  ownerOnly?: boolean;
  /** Any one of these roles. Prefer `module` or `permissions`: an organisation can create its own roles. */
  roles?: readonly RoleCode[];
  /** This module is open to the user. */
  module?: Module;
  /** All of these permissions. */
  permissions?: readonly Permission[];
  /** At least one of these permissions. */
  anyPermission?: readonly Permission[];
};

export const hasPermission = (session: Session | null, permission: Permission) =>
  !!session?.permissions.includes(permission);

export const hasModuleAccess = (session: Session | null, module: Module) =>
  !!session?.modules.some(({ code }) => code === module);

export const hasRole = (session: Session | null, ...roles: readonly RoleCode[]) =>
  !!session?.roles.some(({ code }) => code !== null && roles.includes(code));

/** The one access decision. Guards, hooks and navigation all use it. */
export function canAccess(session: Session | null, rule: AccessRule): boolean {
  if (!session) return false;
  if (rule.accountType && rule.accountType !== getAccountType(session)) return false;
  if (rule.ownerOnly && !session.is_owner) return false;
  if (rule.roles && !hasRole(session, ...rule.roles)) return false;
  if (rule.module && !hasModuleAccess(session, rule.module)) return false;
  if (rule.anyPermission && !rule.anyPermission.some((permission) => hasPermission(session, permission))) return false;
  return (rule.permissions ?? []).every((permission) => hasPermission(session, permission));
}
