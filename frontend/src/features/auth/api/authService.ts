import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';

import type { LoginInput } from '../schema';
import type { LoginResponse } from '../types';

// One function for each endpoint.
export const authService = {
  login: (body: LoginInput) => api.post<LoginResponse>(urls.AUTH.LOGIN, body),
};
