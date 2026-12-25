import { api } from '@/lib/api/client';
import { toQuery } from '@/lib/api/toQuery';
import { urls } from '@/lib/api/urls';
import { MAX_PAGE_SIZE } from '@/lib/pagination';
import type { Paginated } from '@/lib/platform/types';

import type { AuditEvent, OrganisationOption } from '../types';

export type AuditListParams = {
  page: number;
  page_size: number;
  organisation_id: string | null;
  action: string | null;
  actor_id: string | null;
  entity_id: string | null;
};

export const auditLogService = {
  /** For the organisation filter. One page of the largest size the API allows. */
  organisations: (options?: { signal?: AbortSignal }) =>
    api.get<Paginated<OrganisationOption>>(
      `${urls.PLATFORM.ORGANISATIONS}${toQuery({ page: 1, page_size: MAX_PAGE_SIZE })}`,
      options,
    ),
  list: (params: AuditListParams, options?: { signal?: AbortSignal }) =>
    api.get<Paginated<AuditEvent>>(`${urls.PLATFORM.AUDIT_EVENTS}${toQuery(params)}`, options),
};
