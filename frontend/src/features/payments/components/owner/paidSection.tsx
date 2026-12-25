'use client';

import { addDays } from 'date-fns';
import { CheckIcon, ClockIcon, ReceiptTextIcon, XIcon } from 'lucide-react';
import Link from 'next/link';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { PageHeader } from '@/components/pageHeader';
import { Button } from '@/components/ui/button';
import { formatDay } from '@/lib/formatDate';
import { formatMoney } from '@/lib/platform/money';

import { useOwnBilling } from '../../api/hooks/useOwnBilling';
import { useOwnOrder } from '../../api/hooks/useOwnOrder';
import { formatCredits } from '../../display';
import type { Order } from '../../types';
import { CheckingPaymentView } from './checkingPaymentView';
import { ConfirmingPaymentView } from './confirmingPaymentView';
import { ResultView } from './resultView';

const toBilling = (
  <Button nativeButton={false} render={<Link href="/billing" />}>
    Go to payments
  </Button>
);

const getDetails = (order: Order) => [
  { label: 'Order', value: order.reference },
  { label: 'Plan', value: `${order.plan_name}, ${formatCredits(order.credits)}` },
];

function Confirmed({ order }: { order: Order }) {
  const { data, isFetching } = useOwnBilling({ isAlwaysFresh: true });
  const { credits, paid_at, valid_days } = order;
  const now = data && !isFetching ? ` You now have ${data.credits_left.toLocaleString('en-IN')}.` : '';

  return (
    <ResultView
      tone="success"
      icon={<CheckIcon />}
      title="Payment confirmed"
      description={`${formatCredits(credits)} are ready to use.${now}`}
      details={[
        ...getDetails(order),
        { label: 'Amount paid', value: formatMoney(order.total_minor, order.currency) },
        ...(paid_at ? [{ label: 'Paid on', value: formatDay(paid_at) }] : []),
        ...(paid_at && valid_days !== null
          ? [{ label: 'Use by', value: formatDay(addDays(new Date(paid_at), valid_days).toISOString()) }]
          : []),
      ]}
      actions={toBilling}
    />
  );
}

function Result({ order }: { order: Order }) {
  const amount = { label: 'Amount', value: formatMoney(order.total_minor, order.currency) };

  if (order.status === 'paid') return <Confirmed order={order} />;
  if (order.status === 'cancelled' || order.status === 'refunded') {
    return (
      <ResultView
        tone="danger"
        icon={<XIcon />}
        title={order.status === 'refunded' ? 'This order was refunded' : 'This order was cancelled'}
        description="It has no credits to use. You can buy a plan again at any time."
        details={[...getDetails(order), amount]}
        actions={toBilling}
      />
    );
  }
  if (order.payment_reported_at) return <CheckingPaymentView order={order} />;
  return (
    <ResultView
      tone="waiting"
      icon={<ClockIcon />}
      title="Waiting for your bank"
      description="Your bank has not confirmed the payment yet. This can take a few minutes. We add the credits and email you as soon as it does, so you can leave this page. Pay again only if no money left your account."
      details={[...getDetails(order), amount]}
      actions={
        <>
          {toBilling}
          <Button variant="outline" nativeButton={false} render={<Link href="/billing/pay" />}>
            Back to payment
          </Button>
        </>
      }
    />
  );
}

/** The page after an online payment. The order in the URL decides what it says, so a reload keeps it. */
export function PaidSection({ orderId }: { orderId: string }) {
  const { data, error, refetch } = useOwnOrder(orderId);

  return (
    <AsyncContent
      data={data}
      error={error}
      onRetry={() => void refetch()}
      loadingLabel="Confirming your payment…"
      skeleton={<ConfirmingPaymentView />}
    >
      {(order) =>
        order ? (
          <Result order={order} />
        ) : (
          <>
            <PageHeader title="Your payment" />
            <EmptyState icon={<ReceiptTextIcon />} title="Order not found" actions={toBilling} />
          </>
        )
      }
    </AsyncContent>
  );
}
