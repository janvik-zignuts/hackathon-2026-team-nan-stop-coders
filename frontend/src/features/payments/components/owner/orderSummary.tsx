import { KeyValueList } from '@/components/keyValueList';
import { Panel } from '@/components/panel';
import { TextLink } from '@/components/textLink';
import { formatMoney } from '@/lib/platform/money';

import { formatValidity } from '../../display';
import type { Order } from '../../types';

export function OrderSummary({ order }: { order: Order }) {
  const money = (minor: number) => formatMoney(minor, order.currency);
  return (
    <Panel as="aside" tone="sun" aria-labelledby="order-summary-title" className="text-sun-foreground">
      <h2 id="order-summary-title">Order summary</h2>
      <KeyValueList
        items={[
          { label: 'Plan', value: order.plan_name },
          { label: 'Interview credits', value: order.credits.toLocaleString('en-IN') },
          { label: 'Valid for', value: formatValidity(order.valid_days) },
          { label: 'Price', value: money(order.price_minor) },
          ...(order.tax_percent > 0 ? [{ label: `GST ${order.tax_percent}%`, value: money(order.tax_minor) }] : []),
        ]}
      />
      <p className="flex flex-wrap items-center justify-between gap-3 border-t border-sun-foreground/20 pt-4 font-extrabold">
        <span className="text-lg">Total to pay</span>
        <span className="text-2xl tabular-nums">{money(order.total_minor)}</span>
      </p>
      <TextLink href="/billing/buy" className="self-start text-inherit hover:text-inherit">
        Change plan
      </TextLink>
    </Panel>
  );
}
