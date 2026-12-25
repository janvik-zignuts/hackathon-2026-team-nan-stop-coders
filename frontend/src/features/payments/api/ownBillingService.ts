import { api } from '@/lib/api/client';
import { toQuery } from '@/lib/api/toQuery';
import { urls } from '@/lib/api/urls';
import type { Paginated } from '@/lib/platform/types';

import type {
  BillingDetails,
  BillingOverview,
  CreditChange,
  Invoice,
  InvoiceItem,
  OnlinePayment,
  OnlinePaymentResult,
  Order,
} from '../types';

export type PageParams = { page: number; page_size: number };
type Options = { signal?: AbortSignal };

const { BILLING } = urls;
// These answers wait for Razorpay.
const ONLINE_TIMEOUT_MS = 40_000;

/** The owner's side of billing. The super admin's is `billingService`. One function for each endpoint. */
export const ownBillingService = {
  overview: (options?: Options) => api.get<BillingOverview>(BILLING.OVERVIEW, options),
  saveDetails: (body: BillingDetails) => api.put<BillingDetails>(BILLING.DETAILS, body),
  orders: (params: PageParams, options?: Options) =>
    api.get<Paginated<Order>>(`${BILLING.ORDERS}${toQuery(params)}`, options),
  /** Replaces an order that was not paid yet. */
  createOrder: (planCode: string) => api.post<Order>(BILLING.ORDERS, { plan_code: planCode }),
  cancelOrder: (id: string) => api.post<Order>(BILLING.CANCEL_ORDER(id)),
  reportPayment: (id: string, body: { reference: string }) => api.post<Order>(BILLING.REPORT_PAYMENT(id), body),
  startOnlinePayment: (id: string) =>
    api.post<OnlinePayment>(BILLING.ONLINE_PAYMENT(id), undefined, { timeoutMs: ONLINE_TIMEOUT_MS }),
  confirmOnlinePayment: (id: string, body: OnlinePaymentResult) =>
    api.post<Order>(BILLING.CONFIRM_ONLINE_PAYMENT(id), body, { timeoutMs: ONLINE_TIMEOUT_MS }),
  /** Once for each organisation. Cancels an order that was not paid yet. */
  switchToFree: () => api.post<BillingOverview>(BILLING.SWITCH_TO_FREE),
  creditHistory: (params: PageParams, options?: Options) =>
    api.get<Paginated<CreditChange>>(`${BILLING.CREDIT_TRANSACTIONS}${toQuery(params)}`, options),
  invoices: (params: PageParams, options?: Options) =>
    api.get<Paginated<InvoiceItem>>(`${BILLING.INVOICES}${toQuery(params)}`, options),
  invoice: (id: string, options?: Options) => api.get<Invoice>(BILLING.INVOICE(id), options),
};
