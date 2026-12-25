'use client';

import { useState } from 'react';

import { KeyValueList } from '@/components/keyValueList';
import { Modal } from '@/components/modal';
import { PageControls } from '@/components/pageControls';
import { SearchInput } from '@/components/searchInput';
import { PAYMENT_METHODS } from '@/lib/forms/paymentFields';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { notify } from '@/lib/notify';
import { DEFAULT_ROWS } from '@/lib/pagination';
import { formatMoney } from '@/lib/platform/money';

import { useDownloadReceipt } from '../api/hooks/useDownloadReceipt';
import { usePayments } from '../api/hooks/usePayments';
import { formatDate } from '../display';
import type { Payment } from '../types';
import { usePaymentsParams } from '../usePaymentsParams';
import { TransactionsHeader } from './billingHeaders';
import { OrganisationFilter } from './organisationFilter';
import { TransactionStatusBadge } from './transactionStatusBadge';
import { TransactionsTableView } from './transactionsTableView';

const toDetails = (payment: Payment) => {
  const money = (minor: number) => formatMoney(minor, payment.currency);
  return [
    { label: 'Status', value: <TransactionStatusBadge status={payment.status} /> },
    { label: 'Organisation', value: payment.organisation_name },
    { label: 'Order', value: payment.order_reference },
    { label: 'Plan', value: payment.plan_name },
    { label: 'Amount', value: money(payment.amount_minor) },
    { label: 'Paid by', value: PAYMENT_METHODS[payment.method] },
    { label: 'Reference', value: payment.reference },
    { label: payment.status === 'failed' ? 'Tried on' : 'Paid on', value: formatDate(payment.paid_on) },
    ...(payment.failure_reason ? [{ label: 'Why it failed', value: payment.failure_reason }] : []),
    ...(payment.note ? [{ label: 'Note', value: payment.note }] : []),
    // Money that went back is not a status, but the record must still say so.
    ...(payment.refund_minor > 0 ? [{ label: 'Paid back', value: money(payment.refund_minor) }] : []),
    ...(payment.refunded_at ? [{ label: 'Paid back on', value: formatDate(payment.refunded_at) }] : []),
  ];
};

export function TransactionsSection() {
  const { params, page, pageSize, setPage, setPageSize, setSearch } = usePaymentsParams();
  const { data, error, isPending, isPlaceholderData, refetch } = usePayments({
    page,
    page_size: pageSize,
    organisation_id: params.organisation_id,
    search: params.search.trim().slice(0, 200),
  });
  useClampPage(isPlaceholderData ? undefined : data?.total, DEFAULT_ROWS);

  const [viewing, setViewing] = useState<Payment | null>(null);
  const downloadReceipt = useDownloadReceipt();
  const download = (payment: Payment) =>
    downloadReceipt.mutate(payment, {
      onSuccess: () => notify.success('Receipt downloaded.'),
      onError: (failure) => notify.danger(failure.message),
    });

  return (
    <>
      <TransactionsHeader />
      <OrganisationFilter />
      <div role="search">
        <SearchInput
          label="Search by organisation, order or reference"
          placeholder="Search transactions"
          value={params.search}
          onValueChange={setSearch}
        />
      </div>

      <div className="flex flex-col gap-4">
        <TransactionsTableView
          payments={data?.items}
          isPending={isPending || isPlaceholderData}
          isFiltered={!!params.search || !!params.organisation_id}
          error={error}
          onRetry={() => void refetch()}
          onView={setViewing}
          onDownload={download}
        />
        <PageControls
          page={page}
          onPageChange={setPage}
          total={data?.total}
          pageSize={pageSize}
          onPageSizeChange={setPageSize}
        />
      </div>

      <Modal open={!!viewing} onOpenChange={(open) => !open && setViewing(null)} title="Transaction details">
        {viewing && <KeyValueList items={toDetails(viewing)} />}
      </Modal>
    </>
  );
}
