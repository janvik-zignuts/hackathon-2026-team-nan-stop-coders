import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';
import { MAX_PAGE_SIZE, type Paged } from '@/lib/pagination';

import type { InviteMemberInput, RoleInput } from '../schema';
import type { Invite, InviteLink, InvitePage, InviteStatus, Member, MemberPage, ModuleOption, Role } from '../types';

type RequestOptions = { signal?: AbortSignal };

export type PageParams = { page: number; page_size: number };
export type InviteListParams = PageParams & { status: InviteStatus | null };

const query = ({ page, page_size }: PageParams) =>
  new URLSearchParams({ page: String(page), page_size: String(page_size) });

/** An empty description means none. */
const roleDetails = ({ name, description }: RoleInput) => ({ name, description: description || null });

// One function for each endpoint.
export const usersService = {
  list: (params: PageParams, options?: RequestOptions) =>
    api.get<MemberPage>(`${urls.TEAM.MEMBERS}?${query(params)}`, options),
  setStatus: (id: string, status: Member['status']) => api.patch<Member>(urls.TEAM.MEMBER(id), { status }),
  setRoles: (id: string, role_ids: string[]) => api.put<Member>(urls.TEAM.MEMBER_ROLES(id), { role_ids }),
  setModules: (id: string, disabled_modules: string[]) =>
    api.put<Member>(urls.TEAM.MEMBER_MODULES(id), { disabled_modules }),
  remove: (id: string) => api.delete<void>(urls.TEAM.MEMBER(id)),

  invites: ({ status, ...params }: InviteListParams, options?: RequestOptions) => {
    const search = query(params);
    if (status) search.set('status', status);
    return api.get<InvitePage>(`${urls.TEAM.INVITES}?${search}`, options);
  },
  invite: (body: InviteMemberInput) => api.post<InviteLink>(urls.TEAM.INVITES, body),
  renewInvite: (id: Invite['id']) => api.post<InviteLink>(urls.TEAM.RENEW_INVITE(id)),
  cancelInvite: (id: Invite['id']) => api.delete<void>(urls.TEAM.INVITE(id)),

  /** One page is enough: the largest page holds more roles than an organisation has. */
  roles: (options?: RequestOptions) => api.get<Paged<Role>>(`${urls.TEAM.ROLES}?page_size=${MAX_PAGE_SIZE}`, options),
  accessOptions: (options?: RequestOptions) => api.get<{ modules: ModuleOption[] }>(urls.TEAM.ACCESS_OPTIONS, options),
  createRole: (input: RoleInput) =>
    api.post<Role>(urls.TEAM.ROLES, { ...roleDetails(input), permissions: input.permissions }),
  /** The API changes the name and the permissions separately. */
  updateRole: async (id: string, input: RoleInput) => {
    await api.patch<Role>(urls.TEAM.ROLE(id), roleDetails(input));
    return api.put<Role>(urls.TEAM.ROLE_PERMISSIONS(id), { permissions: input.permissions });
  },
  deleteRole: (id: string) => api.delete<void>(urls.TEAM.ROLE(id)),
};
