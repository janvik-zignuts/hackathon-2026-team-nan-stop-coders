import { useMutation, useQueryClient } from '@tanstack/react-query';

import { sessionQueries } from '@/lib/auth/sessionQueries';

import { organisationQueries } from '../organisationQueries';
import { organisationService } from '../organisationService';

export function useUpdateOrganisationProfile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: organisationService.updateProfile,
    onSuccess: (overview) => {
      queryClient.setQueryData(organisationQueries.overview().queryKey, overview);
      // The session holds the organisation's name too.
      void queryClient.invalidateQueries({ queryKey: sessionQueries.current().queryKey });
    },
  });
}
