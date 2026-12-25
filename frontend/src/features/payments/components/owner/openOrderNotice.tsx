'use client';

import Link from 'next/link';
import { useState } from 'react';

import { ConfirmDialog } from '@/components/confirmDialog';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';
import { formatMoney } from '@/lib/platform/money';

import { useCancelOwnOrder } from '../../api/hooks/useCancelOwnOrder';
import { formatCredits } from '../../display';
import type { Order } from '../../types';

/** The order that waits for a payment, above everything else on the Payments page. */
export function OpenOrderNotice({ order }: { order: Order }) {
  const cancelOrder = useCancelOwnOrder();
  const [isAsking, setIsAsking] = useState(false);
  const total = formatMoney(order.total_minor, order.currency);
  const isReported = order.payment_reported_at !== null;

  return (
    <Panel
      tone="sun"
      aria-labelledby="open-order-title"
      className="flex-row flex-wrap items-center justify-between text-sun-foreground"
    >
      <div className="min-w-0 flex-1 basis-80 space-y-1">
        <h2 id="open-order-title" className="text-xl">
          {isReported
            ? `We are checking the payment for your ${order.plan_name} order`
            : `Your ${order.plan_name} order is waiting for payment`}
        </h2>
        <p>
          Order {order.reference}, <strong>{total}</strong>
          {order.tax_percent > 0 && ' with GST'}. {formatCredits(order.credits)} are added when the payment is
          confirmed.
        </p>
      </div>
      {isReported ? (
        <Button variant="outline" nativeButton={false} render={<Link href="/billing/pay" />}>
          See the payment
        </Button>
      ) : (
        <div className="flex flex-wrap gap-3">
          <Button type="button" variant="ghost" className="text-inherit" onClick={() => setIsAsking(true)}>
            Cancel order
          </Button>
          <Button nativeButton={false} render={<Link href="/billing/pay" />}>
            Pay {total}
          </Button>
        </div>
      )}
      <ConfirmDialog
        open={isAsking}
        onOpenChange={setIsAsking}
        title="Cancel this order?"
        description={`Order ${order.reference} for ${order.plan_name} is cancelled. You can buy the plan again at any time.`}
        confirmLabel="Yes, cancel it"
        cancelLabel="Keep the order"
        isConfirming={cancelOrder.isPending}
        onConfirm={() =>
          cancelOrder.mutate(order.id, {
            onSuccess: () => notify.success('Order cancelled.'),
            onError: (error) => notify.danger(error.message),
            onSettled: () => setIsAsking(false),
          })
        }
      />
    </Panel>
  );
}
