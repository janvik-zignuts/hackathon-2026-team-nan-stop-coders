'use client';

import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { Modal } from '@/components/modal';
import { PageControls } from '@/components/pageControls';
import { DetailsSkeleton } from '@/components/skeletons';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { notify } from '@/lib/notify';
import { DEFAULT_ROWS } from '@/lib/pagination';
import { formatMoney } from '@/lib/platform/money';

import { useOrder } from '../api/hooks/useOrder';
import { useOrders } from '../api/hooks/useOrders';
import type { AdminOrder, PaymentRecorded } from '../types';
import { usePaymentsParams } from '../usePaymentsParams';
import { SubscriptionsHeader } from './billingHeaders';
import { CancelOrderForm } from './cancelOrderForm';
import { OrderDetails } from './orderDetails';
import { OrganisationFilter } from './organisationFilter';
import { PaymentRecordedView } from './paymentRecordedView';
import { RecordPaymentForm } from './recordPaymentForm';
import { SubscriptionFilters } from './subscriptionFilters';
import { SubscriptionsTableView } from './subscriptionsTableView';

/** The order is kept as it was when the pop-up opened, so a refetch does not change it under the user. */
type Action = { type: 'record' | 'cancel'; order: AdminOrder };

/** A subscription is an order of a plan in the API. */
export function SubscriptionsSection() {
  const { params, page, pageSize, setPage, setPageSize, openOrder, closeOrder } = usePaymentsParams();
  const { data, error, isPending, isPlaceholderData, refetch } = useOrders({
    page,
    page_size: pageSize,
    organisation_id: params.organisation_id,
    search: params.search.trim().slice(0, 200),
    status: params.status,
    payment_reported: params.payment_reported || null,
  });
  useClampPage(isPlaceholderData ? undefined : data?.total, DEFAULT_ROWS);

  const details = useOrder(params.order);
  const [action, setAction] = useState<Action | null>(null);
  const [recorded, setRecorded] = useState<PaymentRecorded | null>(null);

  const startAction = (type: Action['type'], order: AdminOrder) => {
    setRecorded(null);
    setAction({ type, order });
  };
  const closeAction = () => setAction(null);

  const describeAction = () => {
    if (!action) return undefined;
    const { order } = action;
    const name = `${order.organisation_name}, order ${order.reference}`;
    if (action.type === 'cancel') {
      return `${name}. ${
        order.terms === 'pay_later' ? 'Its unused credits are removed. ' : ''
      }A cancelled order cannot be opened again.`;
    }
    return recorded
      ? name
      : `${name}. Total ${formatMoney(order.total_minor, order.currency)}. Record it after you see the money in the bank.`;
  };

  return (
    <>
      <SubscriptionsHeader />
      <OrganisationFilter />
      <SubscriptionFilters />
      <div className="flex flex-col gap-4">
        <SubscriptionsTableView
          orders={data?.items}
          isPending={isPending || isPlaceholderData}
          isFiltered={!!params.search || !!params.status || params.payment_reported || !!params.organisation_id}
          error={error}
          onRetry={() => void refetch()}
          onView={(order) => openOrder(order.id)}
          onRecordPayment={(order) => startAction('record', order)}
          onCancelOrder={(order) => startAction('cancel', order)}
        />

        <PageControls
          page={page}
          onPageChange={setPage}
          total={data?.total}
          pageSize={pageSize}
          onPageSizeChange={setPageSize}
        />
      </div>

      <Modal open={!!params.order} onOpenChange={(open) => !open && closeOrder()} title="Subscription details">
        <AsyncContent
          data={details.data}
          error={details.error}
          onRetry={() => void details.refetch()}
          loadingLabel="Loading the order…"
          skeleton={<DetailsSkeleton rows={8} />}
        >
          {(order) => <OrderDetails order={order} />}
        </AsyncContent>
      </Modal>

      <Modal
        open={!!action}
        onOpenChange={(open) => !open && closeAction()}
        title={action?.type === 'cancel' ? 'Cancel order' : recorded ? 'Payment recorded' : 'Record payment'}
        description={describeAction()}
      >
        {action?.type === 'cancel' && (
          <CancelOrderForm
            orderId={action.order.id}
            onCancelled={() => {
              notify.success('Order cancelled.');
              closeAction();
            }}
          />
        )}
        {action?.type === 'record' &&
          (recorded ? (
            <PaymentRecordedView result={recorded} onDone={closeAction} />
          ) : (
            <RecordPaymentForm order={action.order} onRecorded={setRecorded} />
          ))}
      </Modal>
    </>
  );
}
