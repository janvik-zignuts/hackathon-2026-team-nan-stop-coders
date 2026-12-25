import { DownloadIcon, EyeIcon, FileTextIcon } from 'lucide-react';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { RowMenu, RowMenuItem, RowMenuSkeleton } from '@/components/rowActions';
import { Badge } from '@/components/ui/badge';
import { formatMoney } from '@/lib/platform/money';

import { formatDate, INVOICE_KINDS } from '../display';
import type { InvoiceItem } from '../types';

type InvoiceActions = { onView: (invoice: InvoiceItem) => void; onDownload: (invoice: InvoiceItem) => void };

const getColumns = (actions?: InvoiceActions): DataTableColumn<InvoiceItem>[] => [
  { id: 'number', header: 'Number', isRowHeader: true, cell: (invoice) => invoice.number },
  {
    id: 'kind',
    header: 'Type',
    cell: ({ kind }) => <Badge variant={kind === 'invoice' ? 'success' : 'warning'}>{INVOICE_KINDS[kind]}</Badge>,
  },
  { id: 'plan', header: 'Plan', cell: (invoice) => invoice.plan_name },
  { id: 'issued', header: 'Issued on', cell: (invoice) => formatDate(invoice.issued_on) },
  {
    id: 'total',
    header: 'Total',
    align: 'end',
    cell: ({ total_minor, currency }) => <span className="tabular-nums">{formatMoney(total_minor, currency)}</span>,
  },
  {
    id: 'actions',
    header: 'Actions',
    align: 'end',
    isActions: true,
    cell: (invoice) => (
      <RowMenu label={`Actions for ${invoice.number}`}>
        <RowMenuItem icon={<EyeIcon />} onClick={() => actions?.onView(invoice)}>
          View
        </RowMenuItem>
        <RowMenuItem icon={<DownloadIcon />} onClick={() => actions?.onDownload(invoice)}>
          Download PDF
        </RowMenuItem>
      </RowMenu>
    ),
    skeleton: <RowMenuSkeleton />,
  },
];

type InvoicesTableViewProps = InvoiceActions & {
  invoices: InvoiceItem[] | undefined;
  isPending: boolean;
  isFiltered: boolean;
  error: { message: string } | null;
  onRetry: () => void;
};

export function InvoicesTableView({ invoices, isFiltered, onView, onDownload, ...tableProps }: InvoicesTableViewProps) {
  return (
    <DataTable
      {...tableProps}
      caption="Invoices"
      stackWhenNarrow
      columns={getColumns({ onView, onDownload })}
      data={invoices}
      getRowId={(invoice) => invoice.id}
      emptyState={
        <EmptyState
          icon={<FileTextIcon />}
          title="No invoices yet"
          description={
            isFiltered
              ? 'This organisation has no invoices or credit notes.'
              : 'Invoices and credit notes show here once money is received or paid back.'
          }
        />
      }
    />
  );
}

/** The loading table on its own, for a Suspense fallback. */
export function InvoicesTableSkeleton() {
  return (
    <DataTable
      caption="Invoices"
      stackWhenNarrow
      columns={getColumns()}
      data={undefined}
      getRowId={(invoice) => invoice.id}
      emptyState={null}
      isPending
    />
  );
}
