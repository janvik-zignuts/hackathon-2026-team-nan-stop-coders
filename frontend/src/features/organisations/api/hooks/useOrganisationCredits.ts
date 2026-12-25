import { useQuery } from '@tanstack/react-query';

import { organisationQueries } from '../organisationsQueries';

export const useOrganisationCredits = (id: string) => useQuery(organisationQueries.credits(id));
