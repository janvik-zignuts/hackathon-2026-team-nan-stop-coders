import { useAuth } from '@/lib/auth/useAuth';

import { canAccess, hasModuleAccess, hasPermission, hasRole, type AccessRule } from './access';
import type { Module, Permission } from './permissions';
import type { RoleCode } from './roles';

/** Permission checks for the signed-in user. Everything is refused until the session is known. */
export function usePermissions() {
  const { session, isPending } = useAuth();
  return {
    isPending,
    can: (permission: Permission) => hasPermission(session, permission),
    canAccessModule: (module: Module) => hasModuleAccess(session, module),
    hasRole: (...roles: RoleCode[]) => hasRole(session, ...roles),
    canAccess: (rule: AccessRule) => canAccess(session, rule),
  };
}
