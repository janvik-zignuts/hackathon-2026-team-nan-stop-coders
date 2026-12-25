import { BanIcon, EyeIcon, IndianRupeeIcon, ReceiptTextIcon, SearchXIcon } from 'lucide-react';
import Link from 'next/link';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { RowMenu, RowMenuItem, RowMenuSkeleton } from '@/components/rowActions';
import { formatMoney } from '@/lib/platform/money';

import { formatDate, isOpenOrder } from '../display';
import type { AdminOrder } from '../types';
import { SubscriptionStatus } from './subscriptionStatus';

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
  {
    id: 'validity',
    header: 'Valid for',
    cell: ({ valid_days }) =>
      valid_days === null ? 'No end date' : `${valid_days} ${valid_days === 1 ? 'day' : 'days'}`,
  },
  { id: 'created', header: 'Created', cell: (order) => formatDate(order.created_at) },
  {
    id: 'status',
    header: 'Status',
    cell: ({ status }) => <SubscriptionStatus status={status} />,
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

type SubscriptionsTableViewProps = OrderActions & {
  orders: AdminOrder[] | undefined;
  isPending: boolean;
  isFiltered: boolean;
  error: { message: string } | null;
  onRetry: () => void;
};

export function SubscriptionsTableView({
  orders,
  isFiltered,
  onView,
  onRecordPayment,
  onCancelOrder,
  ...tableProps
}: SubscriptionsTableViewProps) {
  return (
    <DataTable
      {...tableProps}
      caption="Subscriptions"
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
            title="No subscriptions yet"
            description="They show here when a plan is bought or given."
          />
        )
      }
    />
  );
}

/** The loading table on its own, for a Suspense fallback. */
export function SubscriptionsTableSkeleton() {
  const noop = () => {};
  return (
    <DataTable
      caption="Subscriptions"
      stackWhenNarrow
      columns={getColumns({ onView: noop, onRecordPayment: noop, onCancelOrder: noop })}
      data={undefined}
      getRowId={(order) => order.id}
      emptyState={null}
      isPending
    />
  );
}
