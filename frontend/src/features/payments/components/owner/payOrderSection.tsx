'use client';

import { LoaderCircleIcon, LockIcon, ReceiptTextIcon } from 'lucide-react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { OptionCard } from '@/components/optionCard';
import { PageHeader } from '@/components/pageHeader';
import { Panel } from '@/components/panel';
import { PanelSkeleton } from '@/components/skeletons';
import { SplitLayout } from '@/components/splitLayout';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { ApiError } from '@/lib/api/errors';
import { formatMoney } from '@/lib/platform/money';

import { useConfirmOnlinePayment } from '../../api/hooks/useConfirmOnlinePayment';
import { useInvalidateOwnBilling } from '../../api/hooks/useInvalidateOwnBilling';
import { useOwnBilling } from '../../api/hooks/useOwnBilling';
import { useStartOnlinePayment } from '../../api/hooks/useStartOnlinePayment';
import { openRazorpay } from '../../razorpay';
import type { BillingOverview, OnlinePaymentResult, Order } from '../../types';
import { BillingDetailsPanel } from './billingDetailsPanel';
import { CheckingPaymentView } from './checkingPaymentView';
import { ConfirmingPaymentView } from './confirmingPaymentView';
import { OrderSummary } from './orderSummary';
import { TransferPayment } from './transferPayment';

type Method = 'online' | 'transfer';

const isStatus = (error: unknown, status: number) => error instanceof ApiError && error.status === status;
const getMessage = (error: unknown) =>
  error instanceof ApiError
    ? error.message
    : 'The payment window did not open. Check your connection and try again, or pay by transfer.';

/** Everything that can happen around the payment window. The order's own page tells how it ended. */
function useOnlinePayment(order: Order, setIsPaying: (isPaying: boolean) => void, onUnavailable: () => void) {
  const router = useRouter();
  const start = useStartOnlinePayment();
  const confirm = useConfirmOnlinePayment();
  const reload = useInvalidateOwnBilling();
  const [message, setMessage] = useState<string | null>(null);
  // The payment window is done, and the API has not answered yet.
  const [isConfirming, setIsConfirming] = useState(false);

  // `isPaying` and `isConfirming` stay on, so that this page does not change while the next one opens.
  const showResult = () => {
    void reload();
    router.replace(`/billing/paid?${new URLSearchParams({ order: order.id })}`);
  };
  const stop = (text: string | null) => {
    setMessage(text);
    setIsConfirming(false);
    setIsPaying(false);
    void reload(); // the order may be paid already, so nobody is asked to pay twice
  };

  const pay = async () => {
    setMessage(null);
    setIsPaying(true);

    let result: OnlinePaymentResult | null;
    try {
      result = await openRazorpay(await start.mutateAsync(order.id));
    } catch (error) {
      // Paid, cancelled or being checked since this page was opened.
      if (isStatus(error, 409)) return showResult();
      if (isStatus(error, 503)) onUnavailable();
      return stop(getMessage(error));
    }
    if (!result) return stop('You closed the payment window. Nothing is lost: the order still waits for you.');

    setIsConfirming(true);
    try {
      await confirm.mutateAsync([order.id, result]);
    } catch (error) {
      if (isStatus(error, 400)) return stop(getMessage(error));
      // Any other failure says nothing about the money. The next page keeps asking for the order.
    }
    showResult();
  };

  return { pay, message, isConfirming };
}

type PayOrderProps = {
  order: Order;
  billing: BillingOverview;
  isPaying: boolean;
  setIsPaying: (isPaying: boolean) => void;
};

type PaymentPanelProps = Pick<PayOrderProps, 'order' | 'billing' | 'isPaying'> & {
  method: Method;
  setMethod: (method: Method) => void;
  message: string | null;
  onPay: () => void;
};

function PaymentPanel({ order, billing, isPaying, method, setMethod, message, onPay }: PaymentPanelProps) {
  const { can_pay_online: canPayOnline, pay_to } = billing;
  const isOnline = canPayOnline && method === 'online';

  return (
    <Panel aria-labelledby="pay-title" className="gap-6">
      <h2 id="pay-title">{canPayOnline ? 'How do you want to pay?' : 'Pay by bank transfer or UPI'}</h2>
      {canPayOnline && (
        <fieldset disabled={isPaying} aria-labelledby="pay-title" className="flex min-w-0 flex-col gap-3">
          <OptionCard
            type="radio"
            name="method"
            checked={isOnline}
            onChange={() => setMethod('online')}
            description="UPI, card or net banking. Confirmed at once."
          >
            <span className="flex flex-wrap items-center gap-2">
              Pay online <Badge variant="plain">Fastest</Badge>
            </span>
          </OptionCard>
          <OptionCard
            type="radio"
            name="method"
            checked={!isOnline}
            onChange={() => setMethod('transfer')}
            description="You send the money. We check it before your credits start."
          >
            Bank transfer or UPI transfer
          </OptionCard>
        </fieldset>
      )}
      {message && (
        <Alert>
          <AlertDescription className="text-foreground">{message}</AlertDescription>
        </Alert>
      )}
      {isOnline ? (
        <div className="flex flex-col gap-3">
          <Button type="button" className="w-full" disabled={isPaying} aria-busy={isPaying} onClick={onPay}>
            {isPaying ? (
              <LoaderCircleIcon aria-hidden className="animate-spin motion-reduce:animate-none" />
            ) : (
              <LockIcon aria-hidden />
            )}
            {isPaying ? 'Opening the payment window…' : `Pay ${formatMoney(order.total_minor, order.currency)} online`}
          </Button>
          <p className="text-sm text-muted-foreground">
            You pay in the secure window of Razorpay. Your card and bank details never reach Verviq.
          </p>
        </div>
      ) : (
        <TransferPayment order={order} payTo={pay_to} />
      )}
    </Panel>
  );
}

const LAYOUT = 'lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]';

export function PayOrderSkeleton() {
  return (
    <SplitLayout className={LAYOUT}>
      <PanelSkeleton rows={5} />
      <PanelSkeleton rows={5} />
    </SplitLayout>
  );
}

function PayOrder({ order, billing, isPaying, setIsPaying }: PayOrderProps) {
  // Kept here and not in the panel, which is gone while the payment is confirmed.
  const [method, setMethod] = useState<Method>(billing.can_pay_online ? 'online' : 'transfer');
  const { pay, message, isConfirming } = useOnlinePayment(order, setIsPaying, () => setMethod('transfer'));

  if (isConfirming) return <ConfirmingPaymentView />;
  return (
    <>
      <PageHeader
        title="Pay for your order"
        description={`Order ${order.reference}. The price is fixed for this order.`}
      />
      <SplitLayout className={LAYOUT}>
        <PaymentPanel
          order={order}
          billing={billing}
          isPaying={isPaying}
          method={method}
          setMethod={setMethod}
          message={message}
          onPay={() => void pay()}
        />
        <div className="flex min-w-0 flex-col gap-6">
          <OrderSummary order={order} />
          <BillingDetailsPanel details={billing.billing_details} states={billing.states} />
        </div>
      </SplitLayout>
    </>
  );
}

/** Pays the one order that waits for a payment. */
export function PayOrderSection() {
  const { data, error, refetch } = useOwnBilling();
  // Kept from the click until the next page: once it is paid, the API no longer lists it as open.
  const [paying, setPaying] = useState<Order | null>(null);

  return (
    <AsyncContent
      data={data}
      error={error}
      onRetry={() => void refetch()}
      loadingLabel="Loading your order…"
      skeleton={<PayOrderSkeleton />}
    >
      {(billing) => {
        const order = paying ?? billing.open_order;
        if (!order) {
          return (
            <>
              <PageHeader title="Pay for your order" />
              <EmptyState
                icon={<ReceiptTextIcon />}
                title="No order to pay"
                description="It may be paid or cancelled already. Payments shows all your orders."
                actions={
                  <div className="flex flex-wrap justify-center gap-3">
                    <Button nativeButton={false} render={<Link href="/billing" />}>
                      Go to payments
                    </Button>
                    <Button variant="outline" nativeButton={false} render={<Link href="/billing/buy" />}>
                      Buy credits
                    </Button>
                  </div>
                }
              />
            </>
          );
        }
        if (!paying && order.payment_reported_at) return <CheckingPaymentView order={order} />;
        return (
          <PayOrder
            key={order.id}
            order={order}
            billing={billing}
            isPaying={paying !== null}
            setIsPaying={(isPaying) => setPaying(isPaying ? order : null)}
          />
        );
      }}
    </AsyncContent>
  );
}
