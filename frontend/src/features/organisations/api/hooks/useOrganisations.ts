import { useQuery } from '@tanstack/react-query';

import { organisationQueries } from '../organisationsQueries';
import type { OrganisationListParams } from '../organisationsService';

export const useOrganisations = (params: OrganisationListParams) => useQuery(organisationQueries.list(params));
