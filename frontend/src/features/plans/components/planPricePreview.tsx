'use client';

import { CalculatorIcon } from 'lucide-react';
import { useFormContext, useWatch } from 'react-hook-form';

import { formatMoney, toMinor } from '@/lib/platform/money';
import { cn } from '@/lib/utils';

import type { PlanInput } from '../schema';

/** What is still needed before the price can be worked out. */
function getHint(hasPrice: boolean, hasCredits: boolean) {
  if (hasPrice) return 'Add the credits to see this.';
  if (hasCredits) return 'Add the price to see this.';
  return 'Add the price and credits to see this.';
}

/** What one interview costs with the numbers typed so far. Use inside FormProvider. */
export function PlanPricePreview({ currency }: { currency: string }) {
  const { control } = useFormContext<PlanInput>();
  const [price, credits] = useWatch({ control, name: ['price', 'included_credits'] });
  const amount = price.trim() === '' ? Number.NaN : toMinor(price);
  const count = Number(credits);
  const hasPrice = amount >= 0;
  const hasCredits = Number.isInteger(count) && count >= 1;
  const isKnown = hasPrice && hasCredits;

  return (
    // The same height in both states, so the form does not move while someone types.
    <div
      className={cn(
        'flex min-h-18 items-center gap-3 rounded-lg px-4 py-3 transition-colors motion-reduce:transition-none',
        isKnown ? 'bg-sun-soft text-sun-foreground' : 'bg-muted',
      )}
    >
      <span
        className={cn(
          'flex size-10 shrink-0 items-center justify-center rounded-full',
          isKnown ? 'bg-sun' : 'bg-card text-muted-foreground',
        )}
      >
        <CalculatorIcon aria-hidden className="size-5" />
      </span>
      <div className="min-w-0 flex-1">
        <p className="font-bold">Price per interview</p>
        <p className={cn('text-sm wrap-anywhere', !isKnown && 'text-muted-foreground')}>
          {isKnown
            ? `${formatMoney(amount, currency)} for ${count.toLocaleString('en-IN')} ${count === 1 ? 'interview' : 'interviews'}`
            : getHint(hasPrice, hasCredits)}
        </p>
      </div>
      {isKnown && (
        <strong className="shrink-0 text-2xl font-extrabold tabular-nums">
          {amount === 0 ? 'Free' : formatMoney(Math.round(amount / count), currency)}
        </strong>
      )}
    </div>
  );
}
