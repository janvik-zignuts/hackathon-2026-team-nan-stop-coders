'use client';

import { notify } from '@/lib/notify';

import { useDownloadInvoice } from '../api/hooks/useDownloadInvoice';
import { useInvoice } from '../api/hooks/useInvoice';
import { InvoicePageView } from './invoicePageView';

export function InvoiceSection({ invoiceId, onBack }: { invoiceId: string; onBack: () => void }) {
  const { data, error, refetch } = useInvoice(invoiceId);
  const downloadInvoice = useDownloadInvoice();

  return (
    <InvoicePageView
      invoice={data}
      error={error}
      onRetry={() => void refetch()}
      backLabel="Back to invoices"
      onBack={onBack}
      isDownloading={downloadInvoice.isPending}
      onDownload={({ id }) =>
        downloadInvoice.mutate(id, {
          onSuccess: () => notify.success('Invoice downloaded.'),
          onError: (failure) => notify.danger(failure.message),
        })
      }
    />
  );
}
