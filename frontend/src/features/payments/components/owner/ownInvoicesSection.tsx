'use client';

import { FileTextIcon } from 'lucide-react';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { PageControls } from '@/components/pageControls';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatMoney } from '@/lib/platform/money';

import { useOwnInvoices } from '../../api/hooks/useOwnInvoices';
import { formatDate, INVOICE_KINDS } from '../../display';
import type { InvoiceItem } from '../../types';
import { useOwnBillingParams } from '../../useOwnBillingParams';

const getColumns = (onView: (id: string) => void): DataTableColumn<InvoiceItem>[] => [
  {
    id: 'number',
    header: 'Number',
    isRowHeader: true,
    cell: ({ number, kind }) => (
      <span className="flex flex-wrap items-center gap-2">
        {number}
        {kind === 'credit_note' && <Badge variant="warning">{INVOICE_KINDS[kind]}</Badge>}
      </span>
    ),
  },
  { id: 'plan', header: 'Plan', cell: ({ plan_name }) => plan_name },
  { id: 'date', header: 'Date', cell: ({ issued_on }) => formatDate(issued_on) },
  {
    id: 'total',
    header: 'Total with GST',
    align: 'end',
    cell: ({ total_minor, currency }) => <span className="tabular-nums">{formatMoney(total_minor, currency)}</span>,
  },
  {
    id: 'actions',
    header: 'Actions',
    align: 'end',
    isActions: true,
    cell: ({ id, number }) => (
      <Button type="button" variant="ghost" onClick={() => onView(id)}>
        View<span className="sr-only"> {number}</span>
      </Button>
    ),
  },
];

export function OwnInvoicesSection() {
  const { params, setPage, setPageSize, openInvoice } = useOwnBillingParams();
  const page = params.invoices_page;
  const pageSize = params.invoices_rows;
  const { data, error, isPending, isPlaceholderData, refetch } = useOwnInvoices({ page, page_size: pageSize });

  return (
    <section aria-labelledby="invoices-title" className="flex flex-col gap-4">
      {/* The tab shows this name already. */}
      <h2 id="invoices-title" className="sr-only">
        Invoices
      </h2>
      <DataTable
        caption="Invoices"
        stackWhenNarrow
        columns={getColumns(openInvoice)}
        data={data?.items}
        getRowId={({ id }) => id}
        isPending={isPending || isPlaceholderData}
        error={error}
        onRetry={() => void refetch()}
        skeletonRows={3}
        emptyState={
          <EmptyState
            icon={<FileTextIcon />}
            title="No invoices yet"
            description="You get an invoice for every payment."
          />
        }
      />
      <PageControls
        page={page}
        pageSize={pageSize}
        total={data?.total}
        onPageChange={setPage('invoices_page')}
        onPageSizeChange={setPageSize('invoices_page')}
      />
    </section>
  );
}
