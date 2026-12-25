import * as z from 'zod';

import { paymentSchema } from '@/lib/forms/paymentFields';
import { formatMoney, toMinor } from '@/lib/platform/money';

import type { AdminOrder, Payment, RefundCreate } from './types';

/** The shared payment rules, and what the backend checks against this order. */
export const orderPaymentSchema = (order: AdminOrder) =>
  paymentSchema.refine((value) => !value.amount || toMinor(value.amount) === order.total_minor || value.note !== '', {
    path: ['note'],
    message: 'The amount differs from the order. Please add a note.',
  });

// The backend's `CancelOrder`.
export const cancelOrderSchema = z.object({
  reason: z.string().trim().max(1000, 'Use 1000 characters or fewer.'),
});
export type CancelOrderInput = z.infer<typeof cancelOrderSchema>;

// The backend's `RefundCreate`. A Razorpay refund gets its number from Razorpay.
export const refundSchema = (payment: Payment) =>
  z.object({
    amount: z
      .string()
      .trim()
      .regex(/^$|^\d+(\.\d{1,2})?$/, 'Enter an amount in rupees, such as 1180.50.')
      .refine(
        (value) => value === '' || (toMinor(value) >= 1 && toMinor(value) <= payment.amount_minor),
        `Enter an amount up to ${formatMoney(payment.amount_minor, payment.currency)}.`,
      ),
    reference:
      payment.method === 'razorpay'
        ? z.string()
        : z.string().trim().min(3, 'Enter the transfer number of the refund.').max(100, 'Use 100 characters or fewer.'),
    reason: z.string().trim().min(3, 'Say why, in at least 3 characters.').max(1000, 'Use 1000 characters or fewer.'),
  });
export type RefundInput = z.infer<ReturnType<typeof refundSchema>>;

export const toRefundBody = ({ amount, reference, reason }: RefundInput): RefundCreate => ({
  reason,
  ...(amount ? { amount_minor: toMinor(amount) } : {}),
  ...(reference ? { reference } : {}),
});
