import { useMutation, useQueryClient } from '@tanstack/react-query';

import { ownBillingQueries } from '../ownBillingQueries';
import { ownBillingService } from '../ownBillingService';

export function useSaveBillingDetails() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ownBillingService.saveDetails,
    onSuccess: (billing_details) =>
      queryClient.setQueryData(
        ownBillingQueries.overview().queryKey,
        (current) => current && { ...current, billing_details },
      ),
  });
}
