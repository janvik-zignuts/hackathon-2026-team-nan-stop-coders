import * as z from 'zod';

import { paymentSchema } from '@/lib/forms/paymentFields';
import { toMinor } from '@/lib/platform/money';

import type { AdminOrder } from './types';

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
