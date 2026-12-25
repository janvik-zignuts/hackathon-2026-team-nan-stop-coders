'use client';

import Link from 'next/link';
import { useState } from 'react';

import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

import { PLANS } from '../content';

const rupees = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 });

const MIN_INTERVIEWS = 10;
const MAX_INTERVIEWS = PLANS[PLANS.length - 1].interviews;

const thumbClass =
  '[&::-moz-range-thumb]:size-7 [&::-moz-range-thumb]:rounded-full [&::-moz-range-thumb]:border-4 [&::-moz-range-thumb]:border-primary [&::-moz-range-thumb]:bg-sun [&::-webkit-slider-thumb]:size-7 [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:border-4 [&::-webkit-slider-thumb]:border-primary [&::-webkit-slider-thumb]:bg-sun';

/** Marks the smallest plan that covers the number of interviews the visitor needs. */
export function PlanPicker() {
  const [needed, setNeeded] = useState(120);
  const fit = PLANS.find((plan) => needed <= plan.interviews) ?? PLANS[PLANS.length - 1];
  const filled = ((needed - MIN_INTERVIEWS) / (MAX_INTERVIEWS - MIN_INTERVIEWS)) * 100;

  return (
    <>
      <div data-reveal className="mx-auto flex w-full max-w-180 flex-col gap-4 rounded-xl bg-background p-5 md:p-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <label htmlFor="interviews-needed" className="text-lg font-bold">
            Interviews you plan in the next 30 days
          </label>
          <span
            aria-hidden
            className="rounded-full bg-primary px-5 py-1 text-2xl font-extrabold text-primary-foreground tabular-nums"
          >
            {needed}
          </span>
        </div>
        <input
          id="interviews-needed"
          type="range"
          min={MIN_INTERVIEWS}
          max={MAX_INTERVIEWS}
          step={10}
          value={needed}
          onChange={(event) => setNeeded(event.target.valueAsNumber)}
          aria-describedby="plan-fit"
          className={cn('h-3 w-full cursor-pointer appearance-none rounded-full', thumbClass)}
          style={{
            background: `linear-gradient(to right, var(--primary) ${filled}%, var(--border) ${filled}%)`,
          }}
        />
        <p id="plan-fit" role="status" className="text-center font-bold">
          {fit.name} fits: {rupees.format(fit.price)} for up to {fit.interviews} interviews. You would have{' '}
          {fit.interviews - needed} left.
        </p>
      </div>
      <div className="grid gap-4 pt-3 lg:grid-cols-3 lg:gap-6">
        {PLANS.map(({ name, price, interviews, validDays, className }) => {
          const isFit = name === fit.name;
          return (
            <article
              key={name}
              data-reveal
              className={cn(
                'relative flex flex-col gap-5 rounded-xl p-6 transition-colors duration-300 md:p-8',
                isFit ? 'bg-primary text-primary-foreground' : 'bg-background',
              )}
            >
              {isFit && (
                <Badge variant="sun" className="absolute -top-3 left-1/2 -translate-x-1/2 motion-safe:animate-step">
                  Fits your number
                </Badge>
              )}
              <span className={cn('self-start rounded-full px-4 py-1 text-foreground', className)}>
                <h3 className="text-lg">{name}</h3>
              </span>
              <p className="text-[2.75rem] leading-[1.05] font-extrabold tracking-[-0.02em] tabular-nums">
                {rupees.format(price)}
              </p>
              <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-3 [&>dd]:text-end [&>dd]:font-bold [&>dd]:tabular-nums">
                <dt>Interviews</dt>
                <dd>{interviews}</dd>
                <dt>Price for each</dt>
                <dd>{rupees.format(price / interviews)}</dd>
                <dt>Valid for</dt>
                <dd>{validDays} days</dd>
              </dl>
              {/* How much of this plan the visitor's number would use. The line above says the result in words. */}
              <div
                aria-hidden
                className={cn('h-2 overflow-hidden rounded-full', isFit ? 'bg-primary-hover' : 'bg-muted')}
              >
                <div
                  className={cn('h-full rounded-full transition-[width] duration-300', isFit ? 'bg-sun' : 'bg-primary')}
                  style={{ width: `${Math.min(100, (needed / interviews) * 100)}%` }}
                />
              </div>
              <Button
                variant={isFit ? 'sun' : 'outline'}
                nativeButton={false}
                render={<Link href="/register" />}
                className={cn('w-full', isFit && 'focus-visible:outline-primary-foreground')}
              >
                Register for {name}
              </Button>
            </article>
          );
        })}
      </div>
    </>
  );
}
