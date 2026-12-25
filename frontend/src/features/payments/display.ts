import { format, parseISO } from 'date-fns';

import type {
  AdminOrder,
  Invoice,
  InvoiceItem,
  InvoiceParty,
  OrderStatus,
  OrderTerms,
  Payment,
  PaymentStatus,
} from './types';

/**
 * Two statuses only. A refund takes the unused credits away, so it ends the subscription like a cancellation.
 * null: the money has not arrived, so it is neither of the two.
 */
export const SUBSCRIPTION_STATUS_DISPLAY = {
  paid: { label: 'Completed', variant: 'success' },
  cancelled: { label: 'Cancelled', variant: 'destructive' },
  refunded: { label: 'Cancelled', variant: 'destructive' },
  awaiting_payment: null,
  overdue: null,
} as const satisfies Record<OrderStatus, { label: string; variant: string } | null>;

/** Two results only. A payment that was paid back did arrive: its details say what went back. */
export const PAYMENT_STATUS_DISPLAY = {
  received: { label: 'Completed', variant: 'success' },
  refunded: { label: 'Completed', variant: 'success' },
  failed: { label: 'Failed', variant: 'destructive' },
} as const satisfies Record<PaymentStatus, { label: string; variant: string }>;

/** Nothing was received for a failed payment. */
export const hasReceipt = ({ status }: Payment) => status !== 'failed';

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

/** A slash is not allowed in a file name. */
export const getInvoiceFileName = ({ kind, number }: InvoiceItem) =>
  `${INVOICE_KINDS[kind]} ${number.replaceAll('/', '-')}`;

/** The address, state and GST number, without the ones that are not known. */
export function getPartyLines({ address, state_name, state_code, gst_number }: InvoiceParty): string[] {
  const state = state_name && state_code ? `${state_name} (${state_code})` : state_name || state_code;
  return [address, state && `State: ${state}`, gst_number && `GSTIN: ${gst_number}`].filter(Boolean);
}

/** CGST and SGST each take half of the rate; IGST takes all of it. */
export const getTaxLines = ({ cgst_minor, sgst_minor, igst_minor, tax_percent }: Invoice) =>
  [
    { label: `CGST (${tax_percent / 2}%)`, minor: cgst_minor },
    { label: `SGST (${tax_percent / 2}%)`, minor: sgst_minor },
    { label: `IGST (${tax_percent}%)`, minor: igst_minor },
  ].filter(({ minor }) => minor !== 0);

/** A day or a time from the API. `parseISO` reads a plain day as local, so it never shifts to the day before. */
export const formatDate = (value: string) => format(parseISO(value), 'd MMM yyyy');

/** Still waiting for money, so it can be paid or cancelled. */
export const isOpenOrder = ({ status }: AdminOrder) => status === 'awaiting_payment' || status === 'overdue';
