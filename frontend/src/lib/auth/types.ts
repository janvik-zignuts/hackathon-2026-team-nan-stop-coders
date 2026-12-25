import type { Module, Permission } from '@/lib/rbac/permissions';
import type { RoleCode } from '@/lib/rbac/roles';

/** Answer of `POST /auth/login` and `GET /auth/me`: `CurrentUserRead` in the backend. */
export type Session = {
  user: { id: string; name: string; email: string; is_platform_admin: boolean };
  /** null for the super admin, who belongs to no organisation. */
  organisation: { id: string; name: string } | null;
  is_owner: boolean;
  /** Empty for the super admin. */
  roles: { id: string; code: RoleCode | null; name: string }[];
  /** The modules this person can use, in menu order. Empty for the super admin. */
  modules: { code: Module; name: string }[];
  /** Resolved by the API from the roles, so a role can change without a frontend release. */
  permissions: Permission[];
};
