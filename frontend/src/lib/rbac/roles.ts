/** Which of the two logins an account uses. */
export type AccountType = 'super_admin' | 'organisation';

/** Candidates are not here: they join by invite link and have no account. */
export type Role = 'super_admin' | 'org_admin' | 'recruiter' | 'reviewer' | 'team_member';

export const ROLE_LABELS: Record<Role, string> = {
  super_admin: 'Super admin',
  org_admin: 'Organisation admin',
  recruiter: 'Recruiter',
  reviewer: 'Reviewer',
  team_member: 'Team member',
};
