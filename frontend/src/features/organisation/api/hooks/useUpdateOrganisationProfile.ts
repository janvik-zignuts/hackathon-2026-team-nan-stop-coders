import { useMutation, useQueryClient } from '@tanstack/react-query';

import { organisationQueries } from '../organisationQueries';
import { organisationService } from '../organisationService';

export function useUpdateOrganisationProfile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: organisationService.updateProfile,
    onSuccess: (overview) => queryClient.setQueryData(organisationQueries.overview().queryKey, overview),
  });
}
