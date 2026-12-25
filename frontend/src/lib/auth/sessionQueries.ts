import { queryOptions } from '@tanstack/react-query';

import { api } from '@/lib/api/client';
import { ApiError } from '@/lib/api/errors';
import { urls } from '@/lib/api/urls';

import type { Session } from './types';

/** null means signed out. That is an expected answer, not an error. */
async function getSession(signal: AbortSignal): Promise<Session | null> {
  try {
    return await api.get<Session>(urls.AUTH.ME, { signal });
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null;
    throw error;
  }
}

export const sessionQueries = {
  current: () => queryOptions({ queryKey: ['session'], queryFn: ({ signal }) => getSession(signal) }),
};
