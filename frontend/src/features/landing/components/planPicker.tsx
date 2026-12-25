'use client';

import { useState } from 'react';

import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';

import { PLANS } from '../content';

const rupees = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 });

const MAX_INTERVIEWS = PLANS[PLANS.length - 1].interviews;

/** Marks the smallest plan that covers the number of interviews the visitor needs. */
export function PlanPicker() {
  const [needed, setNeeded] = useState(120);
  const fit = PLANS.find((plan) => needed <= plan.interviews) ?? PLANS[PLANS.length - 1];

  return (
    <>
      <div data-reveal className="flex max-w-160 flex-col gap-2">
        <label htmlFor="interviews-needed" className="text-lg font-bold">
          Interviews you plan in the next 30 days: <span className="tabular-nums">{needed}</span>
        </label>
        <input
          id="interviews-needed"
          type="range"
          min={10}
          max={MAX_INTERVIEWS}
          step={10}
          value={needed}
          onChange={(event) => setNeeded(event.target.valueAsNumber)}
          aria-describedby="plan-fit"
          className="h-8 w-full cursor-pointer accent-primary"
        />
        <p id="plan-fit" role="status" className="font-bold">
          {fit.name} fits: {rupees.format(fit.price)} for up to {fit.interviews} interviews. You would have{' '}
          {fit.interviews - needed} left.
        </p>
      </div>
      <div className="grid gap-4 lg:grid-cols-3">
        {PLANS.map(({ name, price, interviews, validDays, className }) => (
          <article
            key={name}
            data-reveal
            className={cn(
              'flex flex-col gap-4 rounded-xl border-2 border-transparent p-5 transition-colors md:p-6',
              className,
              name === fit.name && 'border-primary',
            )}
          >
            <div className="flex min-h-7 flex-wrap items-center justify-between gap-3">
              <h3>{name}</h3>
              {name === fit.name && (
                <Badge variant="secondary" className="bg-background">
                  Fits your number
                </Badge>
              )}
            </div>
            <p className="text-[2.5rem] leading-[1.05] font-extrabold tracking-[-0.02em] tabular-nums">
              {rupees.format(price)}
            </p>
            <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-2 [&>dd]:text-end [&>dd]:font-bold [&>dd]:tabular-nums">
              <dt>Interviews</dt>
              <dd>{interviews}</dd>
              <dt>Price for each</dt>
              <dd>{rupees.format(price / interviews)}</dd>
              <dt>Valid for</dt>
              <dd>{validDays} days</dd>
            </dl>
          </article>
        ))}
      </div>
    </>
  );
}
