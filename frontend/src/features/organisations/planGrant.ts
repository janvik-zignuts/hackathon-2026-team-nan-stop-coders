import * as z from 'zod';

import { EMPTY_PAYMENT, paymentSchema, toPaymentBody } from '@/lib/forms/paymentFields';
import { FREE_PLAN_CODE } from '@/lib/platform/publicPlans';

import type { OrderTerms, PlanGrant } from './types';

export const TERMS: Record<OrderTerms, { label: string; hint: string }> = {
  customer_pays: { label: 'Customer pays', hint: 'Credits are added after the payment.' },
  already_paid: { label: 'Already paid', hint: 'Record the money you saw in the bank account.' },
  pay_later: { label: 'Pay later', hint: 'Credits are usable until the payment is overdue.' },
  complimentary: { label: 'Complimentary', hint: 'Given without payment. Say why.' },
};

const today = () => new Date().toLocaleDateString('en-CA');

/** The `plan` field of the invite and "give a plan" forms. Only the fields of the chosen terms are checked. */
export const planGrantSchema = z
  .object({
    plan_code: z.string().min(1, 'Choose a plan.'),
    terms: z.enum(['customer_pays', 'already_paid', 'pay_later', 'complimentary']),
    due_on: z.string(),
    reason: z.string().trim().max(1000, 'Use 1000 characters or fewer.'),
    payment: z.object({
      method: paymentSchema.shape.method,
      reference: z.string(),
      paid_on: z.string(),
      amount: z.string(),
      note: z.string(),
    }),
  })
  .superRefine(({ plan_code, terms, due_on, reason, payment }, context) => {
    if (plan_code === FREE_PLAN_CODE) return;
    const fail = (path: string[], message: string) => context.addIssue({ code: 'custom', path, message });

    if (terms === 'pay_later') {
      // Both are "yyyy-MM-dd" in local time, so text order is date order.
      if (!due_on) fail(['due_on'], 'Enter the day the payment is due.');
      else if (due_on < today()) fail(['due_on'], 'The date cannot be in the past.');
    }
    if (terms === 'complimentary' && reason.length < 3)
      fail(['reason'], 'Say why it is given, in at least 3 characters.');
    if (terms === 'already_paid') {
      for (const issue of paymentSchema.safeParse(payment).error?.issues ?? []) {
        fail(['payment', ...issue.path.map(String)], issue.message);
      }
    }
  });

export type PlanGrantValues = z.infer<typeof planGrantSchema>;

export const EMPTY_PLAN_GRANT: PlanGrantValues = {
  plan_code: FREE_PLAN_CODE,
  terms: 'customer_pays',
  due_on: '',
  reason: '',
  payment: { ...EMPTY_PAYMENT },
};

export function toPlanGrant({ plan_code, terms, due_on, reason, payment }: PlanGrantValues): PlanGrant {
  if (plan_code === FREE_PLAN_CODE) return { plan_code };
  return {
    plan_code,
    terms,
    ...(terms === 'pay_later' && { due_on }),
    ...(terms === 'complimentary' && { reason }),
    ...(terms === 'already_paid' && { payment: toPaymentBody(paymentSchema.parse(payment)) }),
  };
}

/** Every input's name, in screen order. */
export const planGrantFields = [
  'plan.plan_code',
  'plan.terms',
  'plan.due_on',
  'plan.reason',
  'plan.payment.method',
  'plan.payment.reference',
  'plan.payment.paid_on',
  'plan.payment.amount',
  'plan.payment.note',
] as const;
