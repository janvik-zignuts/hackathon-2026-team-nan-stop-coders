import type { Permission } from '@/lib/rbac/permissions';
import type { AccountType, Role } from '@/lib/rbac/roles';

/** Answer of `POST /auth/login` and `GET /auth/me`. Change this to match the backend's schema. */
export type Session = {
  user: { id: string; name: string; email: string };
  account_type: AccountType;
  role: Role;
  /** null for the super admin, who belongs to no organisation. */
  organisation: { id: string; name: string } | null;
  /** Resolved by the API from the role, so a role can change without a frontend release. */
  permissions: Permission[];
};
