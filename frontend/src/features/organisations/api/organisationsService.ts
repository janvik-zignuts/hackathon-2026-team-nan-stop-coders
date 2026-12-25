import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';

import type { InviteOrganisationInput } from '../schema';
import type {
  OrganisationInvite,
  OrganisationPage,
  OrganisationProfile,
  OrganisationStatus,
  OrganisationUpdate,
  OwnerInviteLink,
} from '../types';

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
  /** For an invited organisation. The old link stops working. */
  renewInvite: (id: string) => api.post<OwnerInviteLink>(urls.PLATFORM.RENEW_OWNER_INVITE(id)),
  /** Used here only to cancel an invite. It also removes its link and frees the email. */
  remove: (id: string) => api.delete<void>(urls.PLATFORM.ORGANISATION(id)),
  get: (id: string, options?: { signal?: AbortSignal }) =>
    api.get<OrganisationProfile>(urls.PLATFORM.ORGANISATION(id), options),
  /** Changes the company details. The people in it are not changed. */
  update: (id: string, body: OrganisationUpdate) =>
    api.patch<OrganisationProfile>(urls.PLATFORM.ORGANISATION(id), body),
};
