import { api } from '@/lib/api/client';
import { urls } from '@/lib/api/urls';

import type { OrganisationProfileInput } from '../schema';
import type { OrganisationOverview } from '../types';

type RequestOptions = { signal?: AbortSignal };

const { CURRENT } = urls.ORGANISATION;

export const organisationService = {
  overview: (options?: RequestOptions) => api.get<OrganisationOverview>(CURRENT, options),
  updateProfile: (input: OrganisationProfileInput) => api.patch<OrganisationOverview>(CURRENT, input),
};
