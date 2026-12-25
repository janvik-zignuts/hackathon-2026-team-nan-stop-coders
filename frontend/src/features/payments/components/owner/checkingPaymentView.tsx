import { ClockIcon } from 'lucide-react';
import Link from 'next/link';

import { Button } from '@/components/ui/button';
import { formatDay } from '@/lib/formatDate';
import { formatMoney } from '@/lib/platform/money';

import { formatCredits } from '../../display';
import type { Order } from '../../types';
import { ResultView } from './resultView';

/** After the owner reported a transfer, until Verviq sees the money. */
export function CheckingPaymentView({ order }: { order: Order }) {
  return (
    <ResultView
      tone="waiting"
      icon={<ClockIcon />}
      title="We are checking your payment"
      description={`Your ${formatCredits(order.credits)} are added when we see the money in our account. We’ll email you then.`}
      details={[
        { label: 'Order', value: order.reference },
        { label: 'Amount', value: formatMoney(order.total_minor, order.currency) },
        ...(order.customer_reference ? [{ label: 'Transfer number', value: order.customer_reference }] : []),
        ...(order.payment_reported_at ? [{ label: 'Reported on', value: formatDay(order.payment_reported_at) }] : []),
      ]}
      actions={
        <Button nativeButton={false} render={<Link href="/billing" />}>
          Go to payments
        </Button>
      }
    />
  );
}
