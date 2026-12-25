'use client';

import { useFormContext, useWatch } from 'react-hook-form';

import { formatMoney, toMinor } from '@/lib/platform/money';

import type { PlanInput } from '../schema';

/** What one interview costs with the numbers typed so far. Use inside FormProvider. */
export function PlanPricePreview({ currency }: { currency: string }) {
  const { control } = useFormContext<PlanInput>();
  const [price, credits] = useWatch({ control, name: ['price', 'included_credits'] });
  const amount = price.trim() === '' ? Number.NaN : toMinor(price);
  const count = Number(credits);
  const isKnown = amount >= 0 && count >= 1;

  return (
    <p className="flex flex-wrap items-baseline justify-between gap-2 rounded-lg bg-sun-soft px-4 py-3 text-sun-foreground">
      <span className="font-bold">Price per interview</span>
      <strong className="text-2xl tabular-nums">
        {isKnown ? formatMoney(Math.round(amount / count), currency) : 'Not set'}
      </strong>
    </p>
  );
}
