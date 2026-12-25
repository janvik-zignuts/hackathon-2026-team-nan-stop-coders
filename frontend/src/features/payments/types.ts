import type { PaymentMethod } from '@/lib/platform/types';

export const ORDER_STATUSES = ['awaiting_payment', 'paid', 'cancelled', 'refunded', 'overdue'] as const;
export type OrderStatus = (typeof ORDER_STATUSES)[number];

export const PAYMENT_STATUSES = ['received', 'failed'] as const;
export type PaymentStatus = (typeof PAYMENT_STATUSES)[number];

export type OrderTerms = 'customer_pays' | 'already_paid' | 'pay_later' | 'complimentary';

/** Money is in paise everywhere. */
export type AdminOrder = {
  id: string;
  reference: string;
  plan_name: string;
  credits: number;
  valid_days: number | null;
  price_minor: number;
  tax_percent: number;
  tax_minor: number;
  total_minor: number;
  currency: string;
  terms: OrderTerms;
  status: OrderStatus;
  due_on: string | null;
  customer_reference: string | null;
  payment_reported_at: string | null;
  paid_at: string | null;
  created_at: string;
  organisation_id: string;
  organisation_name: string;
  reason: string;
};

export type PaymentRecorded = {
  order: AdminOrder;
  email_sent: boolean;
  /** Only for a company without a login. Shown only in this answer. */
  set_password_link: string | null;
};

export type Payment = {
  id: string;
  organisation_id: string;
  organisation_name: string;
  order_id: string;
  order_reference: string;
  plan_name: string;
  amount_minor: number;
  currency: string;
  method: PaymentMethod;
  reference: string;
  paid_on: string;
  note: string;
  /** Stays `received` after a refund: then `refund_minor` is above 0. */
  status: PaymentStatus;
  failure_reason: string | null;
  refund_minor: number;
  refund_reference: string | null;
  refund_reason: string | null;
  refunded_at: string | null;
  created_at: string;
};

export type RefundCreate = { amount_minor?: number; reference?: string; reason: string };

export type InvoiceItem = {
  id: string;
  number: string;
  kind: 'invoice' | 'credit_note';
  issued_on: string;
  plan_name: string;
  total_minor: number;
  currency: string;
};

export type InvoiceParty = {
  name: string;
  address: string;
  state_code: string;
  state_name: string;
  gst_number: string;
};

export type Invoice = InvoiceItem & {
  title: string;
  order_reference: string;
  payment_reference: string;
  seller: InvoiceParty;
  buyer: InvoiceParty;
  service_code: string;
  credits: number;
  tax_percent: number;
  price_minor: number;
  cgst_minor: number;
  sgst_minor: number;
  igst_minor: number;
};
