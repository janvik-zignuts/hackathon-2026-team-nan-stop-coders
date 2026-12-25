import type { QueryClient, QueryKey } from '@tanstack/react-query';

import { PLATFORM_KEYS } from '@/lib/platform/queryKeys';

import { organisationQueries } from './organisationsQueries';

/**
 * A change to one organisation also moves the platform's numbers, its people, its billing and the audit log.
 * Pass another key when the organisation's own detail must not be asked for again, such as after deleting it.
 */
export const refreshAfterChange = (queryClient: QueryClient, organisationKey: QueryKey = organisationQueries.all()) =>
  Promise.all(
    [
      organisationKey,
      PLATFORM_KEYS.overview,
      PLATFORM_KEYS.users,
      PLATFORM_KEYS.billing,
      PLATFORM_KEYS.plans,
      PLATFORM_KEYS.audit,
    ].map((queryKey) => queryClient.invalidateQueries({ queryKey })),
  );
