import { api } from '@/lib/api/client';
import { toQuery } from '@/lib/api/toQuery';
import { urls } from '@/lib/api/urls';
import type { Paginated, PaymentCreate } from '@/lib/platform/types';

import type { AdminOrder, Invoice, InvoiceItem, OrderStatus, Payment, PaymentRecorded, RefundCreate } from '../types';

type ListParams = { page: number; page_size: number; organisation_id: string | null };
export type InvoiceListParams = ListParams;
export type OrderListParams = ListParams & {
  search: string;
  status: OrderStatus | null;
  payment_reported: boolean | null;
};
export type PaymentListParams = ListParams & { search: string };

type Options = { signal?: AbortSignal };

// The answer waits for Razorpay.
const REFUND_TIMEOUT_MS = 40_000;

// One function for each endpoint.
export const billingService = {
  orders: (params: OrderListParams, options?: Options) =>
    api.get<Paginated<AdminOrder>>(`${urls.PLATFORM.ORDERS}${toQuery(params)}`, options),
  order: (id: string, options?: Options) => api.get<AdminOrder>(urls.PLATFORM.ORDER(id), options),
  recordPayment: (orderId: string, body: PaymentCreate) =>
    api.post<PaymentRecorded>(urls.PLATFORM.ORDER_PAYMENT(orderId), body),
  cancelOrder: (orderId: string, body: { reason: string }) => api.post(urls.PLATFORM.CANCEL_ORDER(orderId), body),
  payments: (params: PaymentListParams, options?: Options) =>
    api.get<Paginated<Payment>>(`${urls.PLATFORM.PAYMENTS}${toQuery(params)}`, options),
  /** Razorpay pays an online payment back at once; for the others this records a refund that was already paid. */
  refund: (paymentId: string, body: RefundCreate) =>
    api.post<Payment>(urls.PLATFORM.REFUND_PAYMENT(paymentId), body, { timeoutMs: REFUND_TIMEOUT_MS }),
  invoices: (params: InvoiceListParams, options?: Options) =>
    api.get<Paginated<InvoiceItem>>(`${urls.PLATFORM.INVOICES}${toQuery(params)}`, options),
  invoice: (id: string, options?: Options) => api.get<Invoice>(urls.PLATFORM.INVOICE(id), options),
  /** Only to name the organisation that a list is filtered by. */
  organisation: (id: string, options?: Options) => api.get<{ name: string }>(urls.PLATFORM.ORGANISATION(id), options),
};
