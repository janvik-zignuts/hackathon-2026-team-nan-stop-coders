import type { Session } from '@/lib/auth/types';

/** Which of the two workspaces an account opens. */
export type AccountType = 'super_admin' | 'organisation';

/**
 * The backend's starter roles. A role that an organisation creates itself has no code.
 * Candidates are not here: they join by invite link and have no account.
 */
export type RoleCode = 'organisation_admin' | 'recruiter' | 'interviewer' | 'viewer';

export const getAccountType = (session: Session): AccountType =>
  session.user.is_platform_admin ? 'super_admin' : 'organisation';

/** Role names come from the backend, because an organisation can create its own roles. */
export function getRoleLabel(session: Session): string {
  if (session.user.is_platform_admin) return 'Super admin';
  // The owner has full access without any role.
  return session.roles.map(({ name }) => name).join(', ') || (session.is_owner ? 'Owner' : 'No role');
}
