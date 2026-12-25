import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';

import type { Invite } from '../types';

// One function for each endpoint.
export const invitesService = {
  get: (token: string, options?: { signal?: AbortSignal }) => api.get<Invite>(urls.INVITES.BY_TOKEN(token), options),
};
