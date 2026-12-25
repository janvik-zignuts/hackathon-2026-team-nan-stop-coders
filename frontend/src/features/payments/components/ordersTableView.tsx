import { BanIcon, EyeIcon, IndianRupeeIcon, ReceiptTextIcon, SearchXIcon } from 'lucide-react';
import Link from 'next/link';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { RowMenu, RowMenuItem, RowMenuSkeleton } from '@/components/rowActions';
import { Badge } from '@/components/ui/badge';
import { formatMoney } from '@/lib/platform/money';

import { formatDate, isOpenOrder, isPaymentToCheck, ORDER_STATUS_DISPLAY } from '../display';
import type { AdminOrder } from '../types';

export type OrderActions = {
  onView: (order: AdminOrder) => void;
  onRecordPayment: (order: AdminOrder) => void;
  onCancelOrder: (order: AdminOrder) => void;
};

const getColumns = (actions: OrderActions): DataTableColumn<AdminOrder>[] => [
  {
    id: 'organisation',
    header: 'Organisation',
    isRowHeader: true,
    cell: ({ organisation_id, organisation_name, reference }) => (
      <span className="block wrap-break-word @4xl:max-w-64">
        <Link
          href={`/admin/organisations/${organisation_id}`}
          className="text-primary underline underline-offset-4 hover:text-primary-hover"
        >
          {organisation_name}
        </Link>
        <span className="block font-normal text-muted-foreground">{reference}</span>
      </span>
    ),
  },
  {
    id: 'plan',
    header: 'Plan',
    cell: ({ plan_name, credits }) => (
      <>
        {plan_name}
        <span className="block text-muted-foreground">{credits.toLocaleString('en-IN')} credits</span>
      </>
    ),
  },
  { id: 'created', header: 'Created', cell: (order) => formatDate(order.created_at) },
  {
    id: 'status',
    header: 'Status',
    cell: (order) => (
      <span className="flex flex-wrap gap-1.5">
        <Badge variant={ORDER_STATUS_DISPLAY[order.status].variant}>{ORDER_STATUS_DISPLAY[order.status].label}</Badge>
        {isPaymentToCheck(order) && <Badge variant="sun">Payment to check</Badge>}
      </span>
    ),
  },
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
    cell: (order) => (
      <RowMenu label={`Actions for order ${order.reference}`}>
        <RowMenuItem icon={<EyeIcon />} onClick={() => actions.onView(order)}>
          View details
        </RowMenuItem>
        {isOpenOrder(order) && (
          <>
            <RowMenuItem icon={<IndianRupeeIcon />} onClick={() => actions.onRecordPayment(order)}>
              Record payment
            </RowMenuItem>
            <RowMenuItem icon={<BanIcon />} isDanger onClick={() => actions.onCancelOrder(order)}>
              Cancel order
            </RowMenuItem>
          </>
        )}
      </RowMenu>
    ),
    skeleton: <RowMenuSkeleton />,
  },
];

type OrdersTableViewProps = OrderActions & {
  orders: AdminOrder[] | undefined;
  isPending: boolean;
  isFiltered: boolean;
  error: { message: string } | null;
  onRetry: () => void;
};

export function OrdersTableView({
  orders,
  isFiltered,
  onView,
  onRecordPayment,
  onCancelOrder,
  ...tableProps
}: OrdersTableViewProps) {
  return (
    <DataTable
      {...tableProps}
      caption="Orders"
      stackWhenNarrow
      columns={getColumns({ onView, onRecordPayment, onCancelOrder })}
      data={orders}
      getRowId={(order) => order.id}
      emptyState={
        isFiltered ? (
          <EmptyState icon={<SearchXIcon />} title="No matches" description="Try another search or filter." />
        ) : (
          <EmptyState
            icon={<ReceiptTextIcon />}
            title="No orders yet"
            description="Orders show here when a plan is bought or given."
          />
        )
      }
    />
  );
}

/** The loading table on its own, for a Suspense fallback. */
export function OrdersTableSkeleton() {
  const noop = () => {};
  return (
    <DataTable
      caption="Orders"
      stackWhenNarrow
      columns={getColumns({ onView: noop, onRecordPayment: noop, onCancelOrder: noop })}
      data={undefined}
      getRowId={(order) => order.id}
      emptyState={null}
      isPending
    />
  );
}
