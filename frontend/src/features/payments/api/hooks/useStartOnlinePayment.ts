import { useMutation } from '@tanstack/react-query';

import { ownBillingService } from '../ownBillingService';

/** Changes nothing yet: it only prepares the payment window. */
export const useStartOnlinePayment = () => useMutation({ mutationFn: ownBillingService.startOnlinePayment });
