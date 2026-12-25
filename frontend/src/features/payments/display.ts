import { format, parseISO } from 'date-fns';

import type { AdminOrder, InvoiceItem, OrderStatus, OrderTerms, PaymentStatus } from './types';

export const ORDER_STATUS_DISPLAY = {
  awaiting_payment: { label: 'Awaiting payment', variant: 'warning' },
  overdue: { label: 'Overdue', variant: 'destructive' },
  paid: { label: 'Paid', variant: 'success' },
  cancelled: { label: 'Cancelled', variant: 'secondary' },
  refunded: { label: 'Refunded', variant: 'secondary' },
} as const satisfies Record<OrderStatus, { label: string; variant: string }>;

export const PAYMENT_STATUS_DISPLAY = {
  received: { label: 'Received', variant: 'success' },
  refunded: { label: 'Refunded', variant: 'secondary' },
} as const satisfies Record<PaymentStatus, { label: string; variant: string }>;

export const ORDER_TERMS: Record<OrderTerms, string> = {
  customer_pays: 'Customer pays first',
  already_paid: 'Already paid',
  pay_later: 'Pay later',
  complimentary: 'Complimentary',
};

export const INVOICE_KINDS: Record<InvoiceItem['kind'], string> = {
  invoice: 'Invoice',
  credit_note: 'Credit note',
};

/** A day or a time from the API. `parseISO` reads a plain day as local, so it never shifts to the day before. */
export const formatDate = (value: string) => format(parseISO(value), 'd MMM yyyy');

/** Still waiting for money, so it can be paid or cancelled. */
export const isOpenOrder = ({ status }: AdminOrder) => status === 'awaiting_payment' || status === 'overdue';

export const isPaymentToCheck = (order: AdminOrder) => isOpenOrder(order) && !!order.payment_reported_at;
