import { queryOptions } from '@tanstack/react-query';

import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';

import { PLATFORM_KEYS } from './queryKeys';

/**
 * The payments feature reads the same answer under this key. One cache entry means that a payment
 * also unlocks the menu.
 */
export const OWN_BILLING_OVERVIEW_KEY = [...PLATFORM_KEYS.ownBilling, 'overview'] as const;

/** The part of the billing overview that decides whether the organisation's pages are locked. */
export type OwnCredits = { credits_left: number; can_use_free_plan: boolean };

/** Only the owner may ask: the API refuses everyone else. */
export const ownCreditsQuery = () =>
  queryOptions({
    queryKey: OWN_BILLING_OVERVIEW_KEY,
    queryFn: ({ signal }) => api.get<OwnCredits>(urls.BILLING.OVERVIEW, { signal }),
  });
