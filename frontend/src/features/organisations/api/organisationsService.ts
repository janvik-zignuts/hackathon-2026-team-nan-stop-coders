import { api } from '@/lib/api/client';
import { toQuery } from '@/lib/api/toQuery';
import { urls } from '@/lib/api/urls';
import type { Paginated } from '@/lib/platform/types';

import type { InviteOrganisationInput } from '../schema';
import type {
  CreditSummary,
  CreditTransaction,
  OrganisationDetail,
  OrganisationInvite,
  OrganisationPage,
  OrganisationStatus,
  OrganisationUpdate,
  OwnerInviteLink,
  PlanGiven,
  PlanGrant,
} from '../types';

export type InviteOrganisationBody = Omit<InviteOrganisationInput, 'plan'> & { plan?: PlanGrant };

export type TransactionParams = { page: number; page_size: number };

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
  invite: (body: InviteOrganisationBody) => api.post<OrganisationInvite>(urls.PLATFORM.INVITE_ORGANISATION, body),
  /** For an invited organisation. The old link stops working. */
  renewInvite: (id: string) => api.post<OwnerInviteLink>(urls.PLATFORM.RENEW_OWNER_INVITE(id)),
  /** Deletes it in any status; for an invited one this cancels the invite and frees the email. */
  remove: (id: string) => api.delete<void>(urls.PLATFORM.ORGANISATION(id)),
  get: (id: string, options?: { signal?: AbortSignal }) =>
    api.get<OrganisationDetail>(urls.PLATFORM.ORGANISATION(id), options),
  /** Changes the company details. The people in it are not changed. */
  update: (id: string, body: OrganisationUpdate) => api.patch<OrganisationDetail>(urls.PLATFORM.ORGANISATION(id), body),
  activate: (id: string) => api.post<void>(urls.PLATFORM.ACTIVATE_ORGANISATION(id)),
  deactivate: (id: string, reason: string) => api.post<void>(urls.PLATFORM.DEACTIVATE_ORGANISATION(id), { reason }),
  transferOwnership: (id: string, memberId: string) =>
    api.post<void>(urls.PLATFORM.TRANSFER_OWNERSHIP(id), { member_id: memberId }),
  /** Replaces the whole list. */
  setModules: (id: string, modules: string[]) => api.put<void>(urls.PLATFORM.ORGANISATION_MODULES(id), { modules }),
  givePlan: (id: string, body: PlanGrant) => api.post<PlanGiven>(urls.PLATFORM.ORGANISATION_PLAN(id), body),
  credits: (id: string, options?: { signal?: AbortSignal }) =>
    api.get<CreditSummary>(urls.PLATFORM.ORGANISATION_CREDITS(id), options),
  creditTransactions: (id: string, params: TransactionParams, options?: { signal?: AbortSignal }) =>
    api.get<Paginated<CreditTransaction>>(`${urls.PLATFORM.CREDIT_TRANSACTIONS(id)}${toQuery(params)}`, options),
  adjustCredits: (id: string, body: { amount: number; reason: string }) =>
    api.post<void>(urls.PLATFORM.CREDIT_ADJUSTMENTS(id), body),
};
