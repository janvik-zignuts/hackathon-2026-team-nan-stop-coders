import { KeyValueList } from '@/components/keyValueList';
import { ModalFooter } from '@/components/modal';
import { Button } from '@/components/ui/button';
import { formatMoney } from '@/lib/platform/money';

import { formatDate, isOpenOrder, ORDER_STATUS_DISPLAY, ORDER_TERMS } from '../display';
import type { AdminOrder } from '../types';

type OrderDetailsProps = {
  order: AdminOrder;
  onRecordPayment: () => void;
  onCancelOrder: () => void;
};

export function OrderDetails({ order, onRecordPayment, onCancelOrder }: OrderDetailsProps) {
  const money = (minor: number) => formatMoney(minor, order.currency);
  const items = [
    { label: 'Organisation', value: order.organisation_name },
    { label: 'Reference', value: order.reference },
    { label: 'Status', value: ORDER_STATUS_DISPLAY[order.status].label },
    { label: 'Terms', value: ORDER_TERMS[order.terms] },
    { label: 'Plan', value: order.plan_name },
    { label: 'Credits', value: order.credits.toLocaleString('en-IN') },
    { label: 'Valid for', value: order.valid_days === null ? 'No end date' : `${order.valid_days} days` },
    { label: 'Price', value: money(order.price_minor) },
    { label: `GST (${order.tax_percent}%)`, value: money(order.tax_minor) },
    { label: 'Total', value: money(order.total_minor) },
    { label: 'Created', value: formatDate(order.created_at) },
    ...(order.due_on ? [{ label: 'Due on', value: formatDate(order.due_on) }] : []),
    ...(order.payment_reported_at
      ? [{ label: 'Customer reported payment', value: formatDate(order.payment_reported_at) }]
      : []),
    ...(order.customer_reference ? [{ label: 'Their transfer number', value: order.customer_reference }] : []),
    ...(order.paid_at ? [{ label: 'Paid on', value: formatDate(order.paid_at) }] : []),
    ...(order.reason ? [{ label: 'Reason', value: order.reason }] : []),
  ];

  return (
    <>
      <KeyValueList items={items} className="pb-4" />
      {isOpenOrder(order) && (
        <ModalFooter>
          <Button type="button" variant="outline-destructive" onClick={onCancelOrder}>
            Cancel order
          </Button>
          <Button type="button" onClick={onRecordPayment}>
            Record payment
          </Button>
        </ModalFooter>
      )}
    </>
  );
}
