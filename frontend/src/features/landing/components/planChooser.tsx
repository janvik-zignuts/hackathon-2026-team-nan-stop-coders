'use client';

import Link from 'next/link';
import { useRef, useState } from 'react';

import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatValidity, type PublicPlan } from '@/lib/platform/publicPlans';
import { formatMoney } from '@/lib/platform/money';
import { cn } from '@/lib/utils';

import { gsap, MOTION_OK, useGSAP } from '../motion';
import { PLAN_GRID } from './planGrid';

const TINTS = ['bg-secondary', 'bg-sun-soft', 'bg-coral-soft'];

const thumbClass =
  '[&::-moz-range-thumb]:size-7 [&::-moz-range-thumb]:rounded-full [&::-moz-range-thumb]:border-4 [&::-moz-range-thumb]:border-primary [&::-moz-range-thumb]:bg-sun [&::-webkit-slider-thumb]:size-7 [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:border-4 [&::-webkit-slider-thumb]:border-primary [&::-webkit-slider-thumb]:bg-sun';

const formatInterviews = (count: number) => `${count} ${count === 1 ? 'interview' : 'interviews'}`;
const formatPrice = ({ price_minor, currency }: PublicPlan) =>
  price_minor === 0 ? 'Free' : formatMoney(price_minor, currency);

/** Marks the smallest plan that covers the number of interviews the visitor needs. */
export function PlanChooser({ plans }: { plans: PublicPlan[] }) {
  const root = useRef<HTMLDivElement>(null);
  const bySize = plans.toSorted((a, b) => a.included_credits - b.included_credits || a.price_minor - b.price_minor);
  const max = Math.max(...plans.map((plan) => plan.included_credits));
  // Starts in the middle of the range of plans, so that moving it either way changes the answer.
  const [needed, setNeeded] = useState(() =>
    Math.max(1, Math.round((bySize[Math.floor(bySize.length / 2)]?.included_credits ?? 1) * 0.6)),
  );
  // The plans can change while the page is open.
  const count = Math.min(needed, Math.max(1, max));
  const fit = bySize.find((plan) => count <= plan.included_credits);
  const filled = max > 1 ? ((count - 1) / (max - 1)) * 100 : 0;
  const taxPercent = Math.max(...plans.map((plan) => plan.tax_percent));

  // The plans arrive after the page, so `LandingMotion` does not know them.
  useGSAP(
    () => {
      gsap.matchMedia().add(MOTION_OK, () => {
        gsap.from('[data-plan]', {
          opacity: 0,
          y: 28,
          duration: 0.6,
          ease: 'power3.out',
          stagger: 0.09,
          clearProps: 'opacity,transform',
          scrollTrigger: { trigger: root.current, start: 'top 90%', once: true },
        });
      });
    },
    { scope: root },
  );

  return (
    <div ref={root} className="flex flex-col gap-6">
      {max > 1 && fit && (
        <div data-plan className="mx-auto flex w-full max-w-180 flex-col gap-4 rounded-xl bg-background p-5 md:p-8">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <label htmlFor="interviews-needed" className="text-lg font-bold">
              How many interviews do you plan?
            </label>
            <span
              aria-hidden
              className="rounded-full bg-primary px-5 py-1 text-2xl font-extrabold text-primary-foreground tabular-nums"
            >
              {count}
            </span>
          </div>
          <input
            id="interviews-needed"
            type="range"
            min={1}
            max={max}
            value={count}
            onChange={(event) => setNeeded(event.target.valueAsNumber)}
            aria-describedby="plan-fit"
            className={cn('h-3 w-full cursor-pointer appearance-none rounded-full', thumbClass)}
            style={{ background: `linear-gradient(to right, var(--primary) ${filled}%, var(--border) ${filled}%)` }}
          />
          <p id="plan-fit" role="status" className="text-center font-bold">
            {fit.name} fits: {formatPrice(fit)} for {formatInterviews(fit.included_credits)}. You would have{' '}
            {fit.included_credits - count} left.
          </p>
        </div>
      )}
      <div className={PLAN_GRID}>
        {plans.map((plan, index) => (
          <PlanCard
            key={plan.code}
            plan={plan}
            needed={count}
            isFit={max > 1 && plan.code === fit?.code}
            tint={TINTS[index % TINTS.length]}
          />
        ))}
      </div>
      {taxPercent > 0 && (
        <p className="text-center text-muted-foreground">
          Prices are before GST. {taxPercent}% GST is added when you pay.
        </p>
      )}
    </div>
  );
}

type PlanCardProps = { plan: PublicPlan; needed: number; isFit: boolean; tint?: string };

function PlanCard({ plan, needed, isFit, tint }: PlanCardProps) {
  const { code, name, description, price_minor, currency, included_credits, valid_days, tax_percent, total_minor } =
    plan;
  const isFree = price_minor === 0;

  return (
    <article
      data-plan
      className={cn(
        'relative flex flex-col gap-5 rounded-xl p-6 transition-colors duration-300',
        isFit ? 'bg-primary text-primary-foreground' : 'bg-background',
      )}
    >
      {isFit && (
        <Badge variant="sun" className="absolute -top-3 left-1/2 -translate-x-1/2 motion-safe:animate-step">
          Fits your number
        </Badge>
      )}
      <span className={cn('max-w-full self-start rounded-full px-4 py-1 text-foreground', tint)}>
        <h3 className="text-lg wrap-anywhere">{name}</h3>
      </span>
      <p className="text-[2.5rem] leading-[1.05] font-extrabold tracking-[-0.02em] tabular-nums">{formatPrice(plan)}</p>
      {description && <p>{description}</p>}
      <dl className="mt-auto grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-3 [&>dd]:text-end [&>dd]:font-bold [&>dd]:tabular-nums">
        <dt>Interviews</dt>
        <dd>{included_credits}</dd>
        {!isFree && included_credits > 0 && (
          <>
            <dt>Price for each</dt>
            <dd>{formatMoney(Math.round(price_minor / included_credits), currency)}</dd>
          </>
        )}
        <dt>Valid for</dt>
        <dd>{formatValidity(valid_days)}</dd>
        {!isFree && tax_percent > 0 && (
          <>
            <dt>With GST</dt>
            <dd>{formatMoney(total_minor, currency)}</dd>
          </>
        )}
      </dl>
      {/* How much of this plan the visitor's number would use. The line above says the result in words. */}
      <div aria-hidden className={cn('h-2 overflow-hidden rounded-full', isFit ? 'bg-primary-hover' : 'bg-muted')}>
        <div
          className={cn(
            'h-full origin-left rounded-full transition-transform duration-300 motion-reduce:transition-none',
            isFit ? 'bg-sun' : 'bg-primary',
          )}
          style={{ transform: `scaleX(${included_credits > 0 ? Math.min(1, needed / included_credits) : 0})` }}
        />
      </div>
      <Button
        variant={isFit ? 'sun' : 'outline'}
        nativeButton={false}
        render={<Link href={`/register?plan=${encodeURIComponent(code)}`} />}
        className={cn('w-full', isFit && 'text-sun-foreground focus-visible:outline-primary-foreground')}
      >
        <span className="min-w-0 truncate">{isFree ? `Start with ${name}` : `Choose ${name}`}</span>
      </Button>
    </article>
  );
}
