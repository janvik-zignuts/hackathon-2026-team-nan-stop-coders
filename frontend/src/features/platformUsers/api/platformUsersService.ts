import { api } from '@/lib/api/client';
import { toQuery } from '@/lib/api/toQuery';
import { urls } from '@/lib/api/urls';
import type { Paginated } from '@/lib/platform/types';

import type { PlatformUser, PlatformUserDetail, UserStatus } from '../types';

export type UserListParams = {
  page: number;
  page_size: number;
  search: string;
  status: UserStatus | null;
  organisation_id: string | null;
};

export const platformUsersService = {
  list: (params: UserListParams, options?: { signal?: AbortSignal }) =>
    api.get<Paginated<PlatformUser>>(`${urls.PLATFORM.USERS}${toQuery(params)}`, options),
  get: (id: string, options?: { signal?: AbortSignal }) => api.get<PlatformUserDetail>(urls.PLATFORM.USER(id), options),
  activate: (id: string) => api.post<PlatformUserDetail>(urls.PLATFORM.ACTIVATE_USER(id)),
  deactivate: (id: string) => api.post<PlatformUserDetail>(urls.PLATFORM.DEACTIVATE_USER(id)),
  sendPasswordReset: (id: string) => api.post<void>(urls.PLATFORM.SEND_PASSWORD_RESET(id)),
};
