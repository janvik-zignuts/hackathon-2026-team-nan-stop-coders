import * as z from 'zod';

import type { AdminPlan } from '@/lib/platform/plans';
import { toMinor } from '@/lib/platform/money';

import type { PlanCreate, PlanUpdate } from './types';

const wholeNumber = (min: number, max: number, message: string) =>
  z
    .string()
    .trim()
    .refine((value) => /^\d+$/.test(value) && Number(value) >= min && Number(value) <= max, message);

// The backend's `PlanCreate`. The price is typed in rupees and sent in paise.
export const planSchema = z.object({
  code: z
    .string()
    .trim()
    .min(1, 'Enter a code.')
    .max(40, 'Use 40 characters or fewer.')
    .regex(/^[a-z0-9]+(-[a-z0-9]+)*$/, 'Use small letters, digits and single hyphens, such as campus-2026.'),
  name: z.string().trim().min(1, 'Enter a name.').max(120, 'Use 120 characters or fewer.'),
  description: z.string().trim().max(1000, 'Use 1000 characters or fewer.'),
  price: z
    .string()
    .trim()
    .regex(/^\d+(\.\d{1,2})?$/, 'Enter a price in rupees, such as 6000. Use 0 for free.')
    .refine((value) => !(toMinor(value) > 1_000_000_000), 'The price can be at most ₹1,00,00,000.'),
  included_credits: wholeNumber(1, 100_000, 'Enter a whole number from 1 to 1,00,000.'),
  valid_days: z
    .string()
    .trim()
    .refine(
      (value) => value === '' || (/^\d+$/.test(value) && Number(value) >= 1 && Number(value) <= 3650),
      'Enter 1 to 3650 days, or leave it empty for no end date.',
    ),
  position: wholeNumber(0, 1000, 'Enter a whole number from 0 to 1000.'),
  is_public: z.boolean(),
});

export type PlanInput = z.infer<typeof planSchema>;

export const planFields = planSchema.keyof().options;

export const toPlanInput = (plan?: AdminPlan): PlanInput => ({
  code: plan?.code ?? '',
  name: plan?.name ?? '',
  description: plan?.description ?? '',
  price: plan ? String(plan.price_minor / 100) : '',
  included_credits: plan ? String(plan.included_credits) : '',
  valid_days: plan ? String(plan.valid_days ?? '') : '30',
  position: String(plan?.position ?? 0),
  is_public: plan?.is_public ?? true,
});

export const toPlanCreate = ({ price, included_credits, valid_days, position, ...rest }: PlanInput): PlanCreate => ({
  ...rest,
  price_minor: toMinor(price),
  included_credits: Number(included_credits),
  valid_days: valid_days === '' ? null : Number(valid_days),
  position: Number(position),
});

/** Only what differs from the plan as it was when the form opened. */
export function toPlanUpdate(input: PlanInput, plan: AdminPlan): PlanUpdate {
  const next = toPlanCreate(input);
  const keys = [
    'name',
    'description',
    'price_minor',
    'included_credits',
    'valid_days',
    'is_public',
    'position',
  ] as const;
  return Object.fromEntries(keys.filter((key) => next[key] !== plan[key]).map((key) => [key, next[key]]));
}
