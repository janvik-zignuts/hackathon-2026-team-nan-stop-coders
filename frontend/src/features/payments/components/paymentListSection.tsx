'use client';

import { useState } from 'react';

import { KeyValueList } from '@/components/keyValueList';
import { Modal } from '@/components/modal';
import { PageControls } from '@/components/pageControls';
import { PAYMENT_METHODS } from '@/lib/forms/paymentFields';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { notify } from '@/lib/notify';
import { DEFAULT_ROWS } from '@/lib/pagination';
import { formatMoney } from '@/lib/platform/money';

import { usePayments } from '../api/hooks/usePayments';
import { formatDate, PAYMENT_STATUS_DISPLAY } from '../display';
import { PAYMENT_STATUSES, type Payment } from '../types';
import { usePaymentsParams } from '../usePaymentsParams';
import { PaymentsTableView } from './paymentsTableView';
import { RefundForm } from './refundForm';

const toDetails = (payment: Payment) => {
  const money = (minor: number) => formatMoney(minor, payment.currency);
  return [
    { label: 'Organisation', value: payment.organisation_name },
    { label: 'Order', value: payment.order_reference },
    { label: 'Plan', value: payment.plan_name },
    { label: 'Amount', value: money(payment.amount_minor) },
    { label: 'Paid by', value: PAYMENT_METHODS[payment.method] },
    { label: 'Reference', value: payment.reference },
    { label: payment.status === 'failed' ? 'Tried on' : 'Paid on', value: formatDate(payment.paid_on) },
    { label: 'Recorded on', value: formatDate(payment.created_at) },
    { label: 'Status', value: PAYMENT_STATUS_DISPLAY[payment.status].label },
    ...(payment.failure_reason ? [{ label: 'Why it failed', value: payment.failure_reason }] : []),
    ...(payment.note ? [{ label: 'Note', value: payment.note }] : []),
    ...(payment.refund_minor > 0 ? [{ label: 'Paid back', value: money(payment.refund_minor) }] : []),
    ...(payment.refunded_at ? [{ label: 'Refunded on', value: formatDate(payment.refunded_at) }] : []),
    ...(payment.refund_reference ? [{ label: 'Refund reference', value: payment.refund_reference }] : []),
    ...(payment.refund_reason ? [{ label: 'Refund reason', value: payment.refund_reason }] : []),
  ];
};

export function PaymentListSection() {
  const { params, page, pageSize, setPage, setPageSize } = usePaymentsParams();
  // An order status left in the URL is not a payment status.
  const status = PAYMENT_STATUSES.find((value) => value === params.status) ?? null;
  const { data, error, isPending, isPlaceholderData, refetch } = usePayments({
    page,
    page_size: pageSize,
    organisation_id: params.organisation_id,
    search: params.search.trim().slice(0, 200),
    status,
  });
  useClampPage(isPlaceholderData ? undefined : data?.total, DEFAULT_ROWS);

  const [viewing, setViewing] = useState<Payment | null>(null);
  const [refunding, setRefunding] = useState<Payment | null>(null);

  return (
    <div className="flex flex-col gap-4">
      <PaymentsTableView
        payments={data?.items}
        isPending={isPending || isPlaceholderData}
        isFiltered={!!params.search || !!status || !!params.organisation_id}
        error={error}
        onRetry={() => void refetch()}
        onView={setViewing}
        onRefund={setRefunding}
      />

      <PageControls
        page={page}
        onPageChange={setPage}
        total={data?.total}
        pageSize={pageSize}
        onPageSizeChange={setPageSize}
      />

      <Modal open={!!viewing} onOpenChange={(open) => !open && setViewing(null)} title="Payment details">
        {viewing && <KeyValueList items={toDetails(viewing)} />}
      </Modal>

      <Modal
        open={!!refunding}
        onOpenChange={(open) => !open && setRefunding(null)}
        title="Refund payment"
        description={
          refunding
            ? `${refunding.organisation_name} paid ${formatMoney(refunding.amount_minor, refunding.currency)} by ${PAYMENT_METHODS[refunding.method]}.`
            : undefined
        }
      >
        {refunding && (
          <RefundForm
            payment={refunding}
            onRefunded={() => {
              notify.success('Refund done.');
              setRefunding(null);
            }}
          />
        )}
      </Modal>
    </div>
  );
}
