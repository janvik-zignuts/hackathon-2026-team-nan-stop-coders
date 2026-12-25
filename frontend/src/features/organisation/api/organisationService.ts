import { DEMO_ORGANISATION } from '@/constants/demo/organisation';
import { demoResponse } from '@/lib/demo/demoResponse';

import type { OrganisationProfileInput } from '../schema';
import type { OrganisationOverview } from '../types';

type RequestOptions = { signal?: AbortSignal };

// Demo data until the API is ready. Changes last until the page is reloaded.
let organisation = DEMO_ORGANISATION;

export const organisationService = {
  overview: (options?: RequestOptions): Promise<OrganisationOverview> => demoResponse(organisation, options),
  updateProfile: (input: OrganisationProfileInput): Promise<OrganisationOverview> => {
    organisation = { ...organisation, ...input };
    return demoResponse(organisation);
  },
};
