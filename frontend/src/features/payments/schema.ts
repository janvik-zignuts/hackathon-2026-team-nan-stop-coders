import * as z from 'zod';

import { paymentSchema } from '@/lib/forms/paymentFields';
import { formatMoney, toMinor } from '@/lib/platform/money';

import type { AdminOrder, Payment } from './types';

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

const REFERENCE_MAX = 100;
const isAmount = (value: string) => /^\d+(\.\d{1,2})?$/.test(value);

/** The backend's `RefundCreate`, and what it checks against this payment. The amount is typed in rupees. */
export const refundSchema = ({ amount_minor, currency, method }: Payment) =>
  z.object({
    amount: z
      .string()
      .trim()
      .refine((value) => value === '' || isAmount(value), 'Enter an amount in rupees, such as 1180.50.')
      .refine((value) => !isAmount(value) || toMinor(value) >= 1, 'Enter a valid amount.')
      .refine(
        (value) => !isAmount(value) || toMinor(value) <= amount_minor,
        `Enter ${formatMoney(amount_minor, currency)} or less.`,
      ),
    // Razorpay gives an online refund its own number, so the field is not shown then.
    reference: z
      .string()
      .trim()
      .max(REFERENCE_MAX, 'Use 100 characters or fewer.')
      .refine((value) => method === 'razorpay' || value.length >= 3, 'Enter the transfer number of the refund.'),
    reason: z.string().trim().min(3, 'Enter at least 3 characters.').max(1000, 'Use 1000 characters or fewer.'),
  });
export type RefundInput = z.infer<ReturnType<typeof refundSchema>>;

// The backend's `PaymentReport`.
export const reportPaymentSchema = z.object({
  reference: z
    .string()
    .trim()
    .min(3, 'Enter the transfer number from your bank or UPI app.')
    .max(REFERENCE_MAX, 'Use 100 characters or fewer.'),
});
export type ReportPaymentInput = z.infer<typeof reportPaymentSchema>;

const GST_NUMBER = /^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$/;

// The backend's `BillingDetails`. It also removes the spaces of a GST number and writes it in capitals.
export const billingDetailsSchema = z
  .object({
    name: z.string().trim().min(1, 'Enter the legal name for the invoice.').max(200, 'Use 200 characters or fewer.'),
    address: z.string().trim().min(5, 'Enter the full address.').max(1000, 'Use 1000 characters or fewer.'),
    state_code: z.string().min(1, 'Choose a state.'),
    gst_number: z
      .string()
      .overwrite((value) => value.replace(/\s/g, '').toUpperCase())
      .refine(
        (value) => value === '' || GST_NUMBER.test(value),
        'A GST number has 15 characters, like 24AAAAA0000A1Z5.',
      ),
  })
  .superRefine(({ gst_number, state_code }, context) => {
    if (!gst_number || gst_number.startsWith(state_code)) return;
    context.addIssue({
      code: 'custom',
      path: ['gst_number'],
      message: `The first two digits must be ${state_code}, the code of your state.`,
    });
  });
export type BillingDetailsInput = z.infer<typeof billingDetailsSchema>;
