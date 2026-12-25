import { useQuery } from '@tanstack/react-query';

import { organisationQueries } from '../organisationQueries';

export const useOrganisationOverview = () => useQuery(organisationQueries.overview());
