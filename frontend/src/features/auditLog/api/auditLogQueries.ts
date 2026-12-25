import { keepPreviousData, queryOptions } from '@tanstack/react-query';

import { PLATFORM_KEYS } from '@/lib/platform/queryKeys';

import { auditLogService, type AuditListParams } from './auditLogService';

export const auditLogQueries = {
  list: (params: AuditListParams) =>
    queryOptions({
      queryKey: [...PLATFORM_KEYS.audit, 'list', params],
      queryFn: ({ signal }) => auditLogService.list(params, { signal }),
      placeholderData: keepPreviousData,
    }),
  organisationOptions: () =>
    queryOptions({
      // Under the organisation lists, so inviting, renaming or removing one refreshes the filter.
      queryKey: [...PLATFORM_KEYS.organisations, 'list', 'auditFilter'],
      queryFn: ({ signal }) => auditLogService.organisations({ signal }),
    }),
};
