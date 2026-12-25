import type { AccountType } from '@/lib/rbac/roles';

import { MOCK_PASSWORD, organisationAccounts, superAdmin } from './accounts';

/** Fills in the login forms during manual testing. The login pages use it only when the mock API is on. */
export const demoLogins: Record<AccountType, { email: string; password: string }> = {
  super_admin: { email: superAdmin.email, password: MOCK_PASSWORD },
  organisation: { email: organisationAccounts[0].email, password: MOCK_PASSWORD },
};
