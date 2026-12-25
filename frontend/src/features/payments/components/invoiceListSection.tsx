'use client';

import { PageControls } from '@/components/pageControls';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { DEFAULT_ROWS, getPageCount } from '@/lib/pagination';

import { useInvoices } from '../api/hooks/useInvoices';
import { usePaymentsParams } from '../usePaymentsParams';
import { InvoicesTableView } from './invoicesTableView';

export function InvoiceListSection() {
  const { params, page, pageSize, setPage, setPageSize, openInvoice } = usePaymentsParams();
  const { data, error, isPending, isPlaceholderData, refetch } = useInvoices({
    page,
    page_size: pageSize,
    organisation_id: params.organisation_id,
  });
  useClampPage(isPlaceholderData ? undefined : data?.total, DEFAULT_ROWS);

  return (
    <div className="flex flex-col gap-4">
      <InvoicesTableView
        invoices={data?.items}
        isPending={isPending || isPlaceholderData}
        isFiltered={!!params.organisation_id}
        error={error}
        onRetry={() => void refetch()}
        onView={(invoice) => openInvoice(invoice.id)}
      />
      <PageControls
        page={page}
        pageCount={data ? getPageCount(data.total, pageSize) : 1}
        onPageChange={setPage}
        total={data?.total}
        pageSize={pageSize}
        onPageSizeChange={setPageSize}
      />
    </div>
  );
}
