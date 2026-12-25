import { format, parseISO } from 'date-fns';

import { FREE_PLAN_CODE } from '@/lib/platform/publicPlans';
import { plural } from '@/lib/plural';

import type {
  AdminOrder,
  BillingOverview,
  CreditChange,
  Invoice,
  InvoiceItem,
  InvoiceParty,
  Order,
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
  failed: { label: 'Failed', variant: 'destructive' },
} as const satisfies Record<PaymentStatus, { label: string; variant: string }>;

/** The API pays back a payment once. */
export const canRefund = ({ status, refund_minor }: Payment) => status === 'received' && refund_minor === 0;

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

const OWN_ORDER_STATUS_DISPLAY = {
  awaiting_payment: { label: 'Awaiting payment', variant: 'sun' },
  overdue: { label: 'Payment overdue', variant: 'warning' },
  paid: { label: 'Paid', variant: 'success' },
  cancelled: { label: 'Cancelled', variant: 'secondary' },
  refunded: { label: 'Refunded', variant: 'secondary' },
} as const satisfies Record<OrderStatus, { label: string; variant: string }>;

/** What the owner sees. A reported transfer still waits for the money, but the owner has done their part. */
export function getOwnOrderStatus({ status, payment_reported_at }: Order) {
  if (status === 'awaiting_payment' && payment_reported_at)
    return { label: 'Checking payment', variant: 'sun' } as const;
  return OWN_ORDER_STATUS_DISPLAY[status];
}

/** One line of the owner's credit history in words. */
export function describeCreditChange({ kind, amount, candidate_name }: CreditChange): string {
  switch (kind) {
    case 'used':
      return `${candidate_name || 'A candidate'} started an interview`;
    case 'added':
      return 'Credits added';
    case 'adjusted':
      return amount > 0 ? 'Credits added by Verviq' : 'Credits removed by Verviq';
    case 'expired':
      return 'Unused credits ended';
    case 'refunded':
      return 'Credits removed after a refund';
    case 'cancelled':
      return 'Credits removed with a cancelled order';
  }
}

export const formatCredits = (credits: number) =>
  `${credits.toLocaleString('en-IN')} ${credits === 1 ? 'credit' : 'credits'}`;

export const formatValidity = (days: number | null) => (days === null ? 'No end date' : plural(days, 'day'));

/** `freeWaiting`: the Free plan was never started, such as after a paid order was cancelled. */
export type CreditStage = 'freeWaiting' | 'free' | 'freeUsed' | 'empty';

/**
 * What to tell the owner about their credits. null: nothing to say, because bought credits are left or an order
 * is open, which has its own notice. The free credits have no end date, so a used up Free plan is still running.
 */
export function getCreditMessage({
  plan,
  packs,
  credits_left,
  open_order,
  can_use_free_plan,
}: BillingOverview): { stage: CreditStage; title: string; description: string } | null {
  if (open_order) return null;
  const isFree = plan?.code === FREE_PLAN_CODE;

  if (credits_left > 0) {
    if (!isFree) return null;
    const isUnused = credits_left >= packs.reduce((total, pack) => total + pack.credits_total, 0);
    const count = plural(credits_left, 'free credit');
    return {
      stage: 'free',
      title: isUnused ? `You have ${count} to start` : `You have ${count} left`,
      description: '1 credit is 1 interview. When your free credits are used, buy more to keep interviewing.',
    };
  }
  if (can_use_free_plan) {
    return {
      stage: 'freeWaiting',
      title: 'Your free credits are waiting',
      description: 'Start the Free plan on the Payments page. You pay nothing for it.',
    };
  }
  return {
    stage: isFree ? 'freeUsed' : 'empty',
    title: isFree ? 'You have used your free credits' : 'You have no credits left',
    description: 'Candidates cannot start a new interview until you buy credits.',
  };
}
