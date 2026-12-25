'use client';

import { ShoppingCartIcon } from 'lucide-react';

import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { PageControls } from '@/components/pageControls';
import { Badge } from '@/components/ui/badge';
import { formatDay } from '@/lib/formatDate';
import { formatMoney } from '@/lib/platform/money';

import { useOwnOrders } from '../../api/hooks/useOwnOrders';
import { formatCredits, getOwnOrderStatus } from '../../display';
import type { Order } from '../../types';
import { useOwnBillingParams } from '../../useOwnBillingParams';

function OrderStatusBadge({ order }: { order: Order }) {
  const { label, variant } = getOwnOrderStatus(order);
  return <Badge variant={variant}>{label}</Badge>;
}

const COLUMNS: DataTableColumn<Order>[] = [
  { id: 'reference', header: 'Order', isRowHeader: true, cell: ({ reference }) => reference },
  { id: 'plan', header: 'Plan', cell: ({ plan_name, credits }) => `${plan_name}, ${formatCredits(credits)}` },
  { id: 'ordered', header: 'Ordered', cell: ({ created_at }) => formatDay(created_at) },
  { id: 'status', header: 'Status', cell: (order) => <OrderStatusBadge order={order} /> },
  {
    id: 'total',
    header: 'Total with GST',
    align: 'end',
    cell: ({ total_minor, currency }) => <span className="tabular-nums">{formatMoney(total_minor, currency)}</span>,
  },
];

export function OwnOrdersSection() {
  const { params, setPage, setPageSize } = useOwnBillingParams();
  const page = params.orders_page;
  const pageSize = params.orders_rows;
  const { data, error, isPending, isPlaceholderData, refetch } = useOwnOrders({ page, page_size: pageSize });

  return (
    <section aria-labelledby="orders-title" className="flex flex-col gap-4">
      {/* The tab shows this name already. */}
      <h2 id="orders-title" className="sr-only">
        Orders
      </h2>
      <DataTable
        caption="Orders"
        stackWhenNarrow
        columns={COLUMNS}
        data={data?.items}
        getRowId={({ id }) => id}
        isPending={isPending || isPlaceholderData}
        error={error}
        onRetry={() => void refetch()}
        skeletonRows={3}
        emptyState={
          <EmptyState icon={<ShoppingCartIcon />} title="No orders yet" description="The plans you buy show here." />
        }
      />
      <PageControls
        page={page}
        pageSize={pageSize}
        total={data?.total}
        onPageChange={setPage('orders_page')}
        onPageSizeChange={setPageSize('orders_page')}
      />
    </section>
  );
}
