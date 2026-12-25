'use client';

import { PageControls } from '@/components/pageControls';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { notify } from '@/lib/notify';
import { DEFAULT_ROWS } from '@/lib/pagination';

import { useDownloadInvoice } from '../api/hooks/useDownloadInvoice';
import { useInvoices } from '../api/hooks/useInvoices';
import { usePaymentsParams } from '../usePaymentsParams';
import { InvoicesHeader } from './billingHeaders';
import { InvoiceSection } from './invoiceSection';
import { InvoicesTableView } from './invoicesTableView';
import { OrganisationFilter } from './organisationFilter';

function InvoiceList() {
  const { params, page, pageSize, setPage, setPageSize, openInvoice } = usePaymentsParams();
  const { data, error, isPending, isPlaceholderData, refetch } = useInvoices({
    page,
    page_size: pageSize,
    organisation_id: params.organisation_id,
  });
  useClampPage(isPlaceholderData ? undefined : data?.total, DEFAULT_ROWS);
  const downloadInvoice = useDownloadInvoice();

  return (
    <>
      <InvoicesHeader />
      <OrganisationFilter />
      <div className="flex flex-col gap-4">
        <InvoicesTableView
          invoices={data?.items}
          isPending={isPending || isPlaceholderData}
          isFiltered={!!params.organisation_id}
          error={error}
          onRetry={() => void refetch()}
          onView={(invoice) => openInvoice(invoice.id)}
          onDownload={(invoice) =>
            downloadInvoice.mutate(invoice.id, {
              onSuccess: () => notify.success(`${invoice.number} downloaded.`),
              onError: (failure) => notify.danger(failure.message),
            })
          }
        />
        <PageControls
          page={page}
          onPageChange={setPage}
          total={data?.total}
          pageSize={pageSize}
          onPageSizeChange={setPageSize}
        />
      </div>
    </>
  );
}

/** The list, or the one invoice that is open in the URL. */
export function InvoicesSection() {
  const { params, closeInvoice } = usePaymentsParams();
  return params.invoice ? <InvoiceSection invoiceId={params.invoice} onBack={closeInvoice} /> : <InvoiceList />;
}
