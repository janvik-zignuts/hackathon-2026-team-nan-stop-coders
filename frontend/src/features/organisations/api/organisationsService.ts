import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';

import type { ApproveOrganisationInput, InviteOrganisationInput, RejectOrganisationInput } from '../schema';
import type { OrganisationInvite, OrganisationPage, OrganisationStatus, OwnerInviteLink } from '../types';

export type OrganisationListParams = {
  page: number;
  page_size: number;
  search: string;
  status: OrganisationStatus | null;
};

// One function for each endpoint.
export const organisationsService = {
  list: ({ page, page_size, search, status }: OrganisationListParams, options?: { signal?: AbortSignal }) => {
    const params = new URLSearchParams({ page: String(page), page_size: String(page_size) });
    if (search) params.set('search', search);
    if (status) params.set('status', status);
    return api.get<OrganisationPage>(`${urls.PLATFORM.ORGANISATIONS}?${params}`, options);
  },
  invite: (body: InviteOrganisationInput) => api.post<OrganisationInvite>(urls.PLATFORM.INVITE_ORGANISATION, body),
  approve: (id: string, body: ApproveOrganisationInput) => api.post<void>(urls.PLATFORM.APPROVE_ORGANISATION(id), body),
  reject: (id: string, body: RejectOrganisationInput) => api.post<void>(urls.PLATFORM.REJECT_ORGANISATION(id), body),
  /** For an invited organisation. The old link stops working. */
  renewInvite: (id: string) => api.post<OwnerInviteLink>(urls.PLATFORM.RENEW_OWNER_INVITE(id)),
  /** For one that never became active. Cancels its invite and frees the email. */
  remove: (id: string) => api.delete<void>(urls.PLATFORM.ORGANISATION(id)),
};
