import { keepPreviousData, queryOptions, skipToken } from '@tanstack/react-query';

import { PLATFORM_KEYS } from '@/lib/platform/queryKeys';

import { billingService, type InvoiceListParams, type OrderListParams, type PaymentListParams } from './billingService';

export const billingQueries = {
  orders: (params: OrderListParams) =>
    queryOptions({
      queryKey: [...PLATFORM_KEYS.billing, 'orders', params],
      queryFn: ({ signal }) => billingService.orders(params, { signal }),
      placeholderData: keepPreviousData,
    }),
  order: (id: string | null) =>
    queryOptions({
      queryKey: [...PLATFORM_KEYS.billing, 'order', id],
      queryFn: id === null ? skipToken : ({ signal }) => billingService.order(id, { signal }),
    }),
  payments: (params: PaymentListParams) =>
    queryOptions({
      queryKey: [...PLATFORM_KEYS.billing, 'payments', params],
      queryFn: ({ signal }) => billingService.payments(params, { signal }),
      placeholderData: keepPreviousData,
    }),
  invoices: (params: InvoiceListParams) =>
    queryOptions({
      queryKey: [...PLATFORM_KEYS.billing, 'invoices', params],
      queryFn: ({ signal }) => billingService.invoices(params, { signal }),
      placeholderData: keepPreviousData,
    }),
  invoice: (id: string) =>
    queryOptions({
      queryKey: [...PLATFORM_KEYS.billing, 'invoice', id],
      queryFn: ({ signal }) => billingService.invoice(id, { signal }),
    }),
  organisationName: (id: string) =>
    queryOptions({
      queryKey: [...PLATFORM_KEYS.organisations, 'name', id],
      queryFn: ({ signal }) => billingService.organisation(id, { signal }),
      select: ({ name }) => name,
    }),
};
