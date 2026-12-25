import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';
import { MAX_PAGE_SIZE } from '@/lib/pagination';

import type { InviteMemberInput } from '../schema';
import type { InviteLink, Member, MemberPage, Role } from '../types';

type RequestOptions = { signal?: AbortSignal };

export type MemberListParams = { page: number; page_size: number };

// One function for each endpoint.
export const usersService = {
  list: ({ page, page_size }: MemberListParams, options?: RequestOptions) =>
    api.get<MemberPage>(
      `${urls.TEAM.MEMBERS}?${new URLSearchParams({ page: String(page), page_size: String(page_size) })}`,
      options,
    ),
  /** One page is enough: the largest page holds more roles than an organisation has. */
  roles: (options?: RequestOptions) =>
    api.get<{ items: Role[] }>(`${urls.TEAM.ROLES}?page_size=${MAX_PAGE_SIZE}`, options),
  invite: (body: InviteMemberInput) => api.post<InviteLink>(urls.TEAM.INVITES, body),
  setStatus: (id: string, status: Member['status']) => api.patch<Member>(urls.TEAM.MEMBER(id), { status }),
  remove: (id: string) => api.delete<void>(urls.TEAM.MEMBER(id)),
};
