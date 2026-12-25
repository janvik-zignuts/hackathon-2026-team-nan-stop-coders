import { useMutation, useQueryClient } from '@tanstack/react-query';

import { downloadInvoicePdf } from '../../pdf/downloadInvoicePdf';
import { billingQueries } from '../billingQueries';

/** The list has only a summary, so the whole invoice is read first. An issued invoice never changes. */
export function useDownloadInvoice() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => downloadInvoicePdf(await queryClient.ensureQueryData(billingQueries.invoice(id))),
  });
}
