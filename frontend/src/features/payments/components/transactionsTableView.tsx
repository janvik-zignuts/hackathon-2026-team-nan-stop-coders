import { DownloadIcon, EyeIcon, IndianRupeeIcon, SearchXIcon, Undo2Icon } from 'lucide-react';
import Link from 'next/link';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { RowMenu, RowMenuItem, RowMenuSkeleton } from '@/components/rowActions';
import { PAYMENT_METHODS } from '@/lib/forms/paymentFields';
import { formatMoney } from '@/lib/platform/money';

import { canRefund, formatDate, hasReceipt } from '../display';
import type { Payment } from '../types';
import { TransactionStatusBadge } from './transactionStatusBadge';

type TransactionActions = {
  onView: (payment: Payment) => void;
  onDownload: (payment: Payment) => void;
  onRefund: (payment: Payment) => void;
};

const getColumns = (actions?: TransactionActions): DataTableColumn<Payment>[] => [
  {
    id: 'organisation',
    header: 'Organisation',
    isRowHeader: true,
    cell: ({ organisation_id, organisation_name, order_reference }) => (
      <span className="block wrap-break-word @4xl:max-w-64">
        <Link
          href={`/admin/organisations/${organisation_id}`}
          className="text-primary underline underline-offset-4 hover:text-primary-hover"
        >
          {organisation_name}
        </Link>
        <span className="block font-normal text-muted-foreground">Order {order_reference}</span>
      </span>
    ),
  },
  { id: 'plan', header: 'Plan', cell: (payment) => payment.plan_name },
  { id: 'paidOn', header: 'Paid on', cell: (payment) => formatDate(payment.paid_on) },
  {
    id: 'method',
    header: 'Paid by',
    cell: ({ method, reference }) => (
      <span className="block wrap-anywhere @4xl:max-w-48">
        {PAYMENT_METHODS[method]}
        <span className="block text-muted-foreground">{reference}</span>
      </span>
    ),
  },
  {
    id: 'status',
    header: 'Status',
    cell: ({ status }) => <TransactionStatusBadge status={status} />,
  },
  {
    id: 'amount',
    header: 'Amount',
    align: 'end',
    cell: ({ amount_minor, currency }) => <span className="tabular-nums">{formatMoney(amount_minor, currency)}</span>,
  },
  {
    id: 'actions',
    header: 'Actions',
    align: 'end',
    isActions: true,
    cell: (payment) => (
      <RowMenu label={`Actions for payment ${payment.reference}`}>
        <RowMenuItem icon={<EyeIcon />} onClick={() => actions?.onView(payment)}>
          View details
        </RowMenuItem>
        {hasReceipt(payment) && (
          <RowMenuItem icon={<DownloadIcon />} onClick={() => actions?.onDownload(payment)}>
            Download receipt
          </RowMenuItem>
        )}
        {canRefund(payment) && (
          <RowMenuItem icon={<Undo2Icon />} isDanger onClick={() => actions?.onRefund(payment)}>
            Refund
          </RowMenuItem>
        )}
      </RowMenu>
    ),
    skeleton: <RowMenuSkeleton />,
  },
];

type TransactionsTableViewProps = TransactionActions & {
  payments: Payment[] | undefined;
  isPending: boolean;
  isFiltered: boolean;
  error: { message: string } | null;
  onRetry: () => void;
};

export function TransactionsTableView({
  payments,
  isFiltered,
  onView,
  onDownload,
  onRefund,
  ...tableProps
}: TransactionsTableViewProps) {
  return (
    <DataTable
      {...tableProps}
      caption="Transactions"
      stackWhenNarrow
      columns={getColumns({ onView, onDownload, onRefund })}
      data={payments}
      getRowId={(payment) => payment.id}
      emptyState={
        isFiltered ? (
          <EmptyState icon={<SearchXIcon />} title="No matches" description="Try another search." />
        ) : (
          <EmptyState
            icon={<IndianRupeeIcon />}
            title="No transactions yet"
            description="Payments show here once money is received."
          />
        )
      }
    />
  );
}

/** The loading table on its own, for a Suspense fallback. */
export function TransactionsTableSkeleton() {
  return (
    <DataTable
      caption="Transactions"
      stackWhenNarrow
      columns={getColumns()}
      data={undefined}
      getRowId={(payment) => payment.id}
      emptyState={null}
      isPending
    />
  );
}
