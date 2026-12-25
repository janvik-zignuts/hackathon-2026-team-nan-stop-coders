import type { Role } from '@/lib/rbac/roles';

export type MockAccount = { id: string; name: string; email: string; role: Role; organisation_id: string | null };

/** Every mock account signs in with this. It protects nothing. */
export const MOCK_PASSWORD = 'Password@123';

/** A single value, not a list: there is exactly one super admin. */
export const superAdmin: MockAccount & { role: 'super_admin' } = {
  id: 'user-super-admin',
  name: 'Priya Shah',
  email: 'superadmin@verviq.test',
  role: 'super_admin',
  organisation_id: null,
};

export const organisations = [
  { id: 'org-acme', name: 'Acme Hiring' },
  { id: 'org-globex', name: 'Globex Talent' },
];

type OrganisationAccount = MockAccount & { role: Exclude<Role, 'super_admin'>; organisation_id: string };

export const organisationAccounts: OrganisationAccount[] = [
  { id: 'user-1', name: 'Asha Mehta', email: 'admin@acme.test', role: 'org_admin', organisation_id: 'org-acme' },
  { id: 'user-2', name: 'Rohan Iyer', email: 'recruiter@acme.test', role: 'recruiter', organisation_id: 'org-acme' },
  { id: 'user-3', name: 'Nina Dsouza', email: 'reviewer@acme.test', role: 'reviewer', organisation_id: 'org-acme' },
  { id: 'user-4', name: 'Karan Patel', email: 'member@acme.test', role: 'team_member', organisation_id: 'org-acme' },
  { id: 'user-5', name: 'Sam Carter', email: 'admin@globex.test', role: 'org_admin', organisation_id: 'org-globex' },
];
