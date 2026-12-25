import { EyeIcon, IndianRupeeIcon, SearchXIcon, Undo2Icon } from 'lucide-react';
import Link from 'next/link';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { RowMenu, RowMenuItem, RowMenuSkeleton } from '@/components/rowActions';
import { Badge } from '@/components/ui/badge';
import { PAYMENT_METHODS } from '@/lib/forms/paymentFields';
import { formatMoney } from '@/lib/platform/money';

import { formatDate, PAYMENT_STATUS_DISPLAY } from '../display';
import type { Payment } from '../types';

type PaymentActions = { onView: (payment: Payment) => void; onRefund: (payment: Payment) => void };

const getColumns = (actions: PaymentActions): DataTableColumn<Payment>[] => [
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
    cell: ({ status }) => (
      <Badge variant={PAYMENT_STATUS_DISPLAY[status].variant}>{PAYMENT_STATUS_DISPLAY[status].label}</Badge>
    ),
  },
  {
    id: 'amount',
    header: 'Amount',
    align: 'end',
    cell: ({ amount_minor, refund_minor, currency }) => (
      <span className="tabular-nums">
        {formatMoney(amount_minor, currency)}
        {refund_minor > 0 && (
          <span className="block text-muted-foreground">{formatMoney(refund_minor, currency)} paid back</span>
        )}
      </span>
    ),
  },
  {
    id: 'actions',
    header: 'Actions',
    align: 'end',
    isActions: true,
    cell: (payment) => (
      <RowMenu label={`Actions for payment ${payment.reference}`}>
        <RowMenuItem icon={<EyeIcon />} onClick={() => actions.onView(payment)}>
          View details
        </RowMenuItem>
        {payment.status === 'received' && payment.refund_minor === 0 && (
          <RowMenuItem icon={<Undo2Icon />} isDanger onClick={() => actions.onRefund(payment)}>
            Refund
          </RowMenuItem>
        )}
      </RowMenu>
    ),
    skeleton: <RowMenuSkeleton />,
  },
];

type PaymentsTableViewProps = PaymentActions & {
  payments: Payment[] | undefined;
  isPending: boolean;
  isFiltered: boolean;
  error: { message: string } | null;
  onRetry: () => void;
};

export function PaymentsTableView({ payments, isFiltered, onView, onRefund, ...tableProps }: PaymentsTableViewProps) {
  return (
    <DataTable
      {...tableProps}
      caption="Payments"
      stackWhenNarrow
      columns={getColumns({ onView, onRefund })}
      data={payments}
      getRowId={(payment) => payment.id}
      emptyState={
        isFiltered ? (
          <EmptyState icon={<SearchXIcon />} title="No matches" description="Try another search or status." />
        ) : (
          <EmptyState
            icon={<IndianRupeeIcon />}
            title="No payments yet"
            description="Successful and failed payments show here."
          />
        )
      }
    />
  );
}
