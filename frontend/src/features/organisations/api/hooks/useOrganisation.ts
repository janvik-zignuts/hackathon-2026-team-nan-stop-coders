import { useQuery } from '@tanstack/react-query';

import { organisationQueries } from '../organisationsQueries';

export const useOrganisation = (id: string | null) => useQuery(organisationQueries.detail(id));
