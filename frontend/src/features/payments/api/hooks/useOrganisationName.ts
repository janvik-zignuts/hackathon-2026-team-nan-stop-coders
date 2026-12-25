import { useQuery } from '@tanstack/react-query';

import { billingQueries } from '../billingQueries';

export const useOrganisationName = (id: string) => useQuery(billingQueries.organisationName(id));
