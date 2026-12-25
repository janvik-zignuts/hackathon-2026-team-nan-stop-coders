import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';

import type { UserInput } from '../schema';
import type { User } from '../types';

type RequestOptions = { signal?: AbortSignal };

// One function for each endpoint.
export const usersService = {
  list: (options?: RequestOptions) => api.get<User[]>(urls.USERS.LIST, options),
  get: (id: string, options?: RequestOptions) => api.get<User>(urls.USERS.BY_ID(id), options),
  create: (body: UserInput) => api.post<User>(urls.USERS.LIST, body),
  update: (id: string, body: Partial<UserInput>) => api.patch<User>(urls.USERS.BY_ID(id), body),
  remove: (id: string) => api.delete<void>(urls.USERS.BY_ID(id)),
};
