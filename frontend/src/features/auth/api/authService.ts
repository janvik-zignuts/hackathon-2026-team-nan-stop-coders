import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';
import type { Session } from '@/lib/auth/types';
import type { AccountType } from '@/lib/rbac/roles';

import type { LoginInput } from '../schema';

// One function for each endpoint. Reading the session is in `lib/auth`, because every feature needs it.
export const authService = {
  login: (body: LoginInput & { account_type: AccountType }) => api.post<Session>(urls.AUTH.LOGIN, body),
  logout: () => api.post<void>(urls.AUTH.LOGOUT),
};
