import * as z from 'zod';

import { toMinor } from '@/lib/platform/money';
import type { PaymentCreate, PaymentMethod } from '@/lib/platform/types';

// The backend's `PaymentCreate`. The amount is typed in rupees and sent in paise.
export const paymentSchema = z.object({
  method: z.enum(['bank_transfer', 'upi', 'cheque', 'other'], 'Choose how it was paid.'),
  reference: z.string().trim().min(3, 'Enter the transfer or cheque number.').max(100, 'Use 100 characters or fewer.'),
  paid_on: z
    .string()
    .min(1, 'Enter the day the money arrived.')
    // Both are "yyyy-MM-dd" in local time, so text order is date order.
    .refine((value) => value <= new Date().toLocaleDateString('en-CA'), 'The date cannot be in the future.'),
  amount: z
    .string()
    .trim()
    .regex(/^$|^\d+(\.\d{1,2})?$/, 'Enter an amount in rupees, such as 1180.50.')
    .refine(
      (value) => value === '' || (toMinor(value) >= 1 && toMinor(value) <= 2_000_000_000),
      'Enter a valid amount.',
    ),
  note: z.string().trim().max(1000, 'Use 1000 characters or fewer.'),
});

export type PaymentInput = z.infer<typeof paymentSchema>;

export const EMPTY_PAYMENT = {
  method: 'bank_transfer',
  reference: '',
  paid_on: '',
  amount: '',
  note: '',
} as const satisfies PaymentInput;

/** Labels for every method a payment can have. Razorpay payments are made online, never typed in. */
export const PAYMENT_METHODS: Record<PaymentMethod, string> = {
  bank_transfer: 'Bank transfer',
  upi: 'UPI',
  cheque: 'Cheque',
  razorpay: 'Razorpay',
  other: 'Other',
};

export const toPaymentBody = ({ amount, ...rest }: PaymentInput): PaymentCreate => ({
  ...rest,
  ...(amount ? { amount_minor: toMinor(amount) } : {}),
});
