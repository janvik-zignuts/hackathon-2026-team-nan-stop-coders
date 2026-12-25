import { ArchiveIcon, ArchiveRestoreIcon, PencilIcon } from 'lucide-react';
import type { ReactNode } from 'react';

import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import type { AdminPlan } from '@/lib/platform/plans';
import { formatMoney } from '@/lib/platform/money';
import { cn } from '@/lib/utils';

import { FREE_PLAN_CODE } from '../types';

const HEADER_TONES = { mint: 'bg-secondary', sun: 'bg-sun-soft', coral: 'bg-coral-soft', muted: 'bg-muted' } as const;

export type PlanTone = keyof typeof HEADER_TONES;

// The card and its skeleton share these, so that nothing moves when the plans arrive.
const CARD = 'flex w-full flex-col overflow-hidden rounded-xl border bg-card';
const HEADER = 'flex flex-col gap-3 p-5';
const BODY = 'flex flex-1 flex-col gap-4 p-5';
const DESCRIPTION = 'line-clamp-2 h-12 wrap-anywhere text-muted-foreground';
const FACTS = 'divide-y text-sm';
const FACT = 'flex h-10 items-center justify-between gap-3';
const FOOTER = 'mt-auto grid grid-cols-2 gap-2 border-t p-4';

/** The grid of the cards. Put it inside a `@container`. */
export const PLAN_GRID = 'grid gap-4 @xl:grid-cols-2 @3xl:grid-cols-3 @5xl:grid-cols-4';

function Fact({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className={FACT}>
      <dt className="shrink-0 text-muted-foreground">{label}</dt>
      <dd className="min-w-0 truncate font-bold tabular-nums">{value}</dd>
    </div>
  );
}

type PlanCardProps = {
  plan: AdminPlan;
  tone: PlanTone;
  onEdit: () => void;
  /** Retires an active plan, restores a retired one. */
  onToggleActive: () => void;
};

export function PlanCard({ plan, tone, onEdit, onToggleActive }: PlanCardProps) {
  const { name, code, description, price_minor, currency, included_credits, valid_days, active_organisations } = plan;
  const isFree = code === FREE_PLAN_CODE;

  return (
    <li className="flex min-w-0">
      <article className={CARD}>
        <div className={cn(HEADER, HEADER_TONES[tone])}>
          <div className="flex h-7 items-center justify-between gap-2">
            <h2 className="min-w-0 truncate text-xl md:text-xl" title={name}>
              {name}
            </h2>
            {!plan.is_public && (
              <Badge variant="plain" title="Only you can give it">
                Private
              </Badge>
            )}
          </div>
          <div>
            <p className="truncate text-[2rem] leading-10 font-extrabold tabular-nums">
              {formatMoney(price_minor, currency)}
            </p>
            <p className="truncate text-sm leading-5">
              {formatMoney(Math.round(price_minor / included_credits), currency)} per interview
            </p>
          </div>
        </div>
        <div className={BODY}>
          <p className={DESCRIPTION} title={description || undefined}>
            {description || 'No description.'}
          </p>
          <dl className={FACTS}>
            <Fact label="Credits" value={included_credits.toLocaleString('en-IN')} />
            <Fact
              label="Valid for"
              value={valid_days === null ? 'No end date' : `${valid_days} ${valid_days === 1 ? 'day' : 'days'}`}
            />
            <Fact label="Organisations" value={active_organisations.toLocaleString('en-IN')} />
            <Fact label="Code" value={<span title={code}>{code}</span>} />
          </dl>
        </div>
        <div className={FOOTER}>
          <Button type="button" variant="outline" className={cn(isFree && 'col-span-2')} onClick={onEdit}>
            <PencilIcon aria-hidden />
            Edit<span className="sr-only"> {name}</span>
          </Button>
          {!isFree && (
            <Button type="button" variant={plan.is_active ? 'outline-destructive' : 'outline'} onClick={onToggleActive}>
              {plan.is_active ? <ArchiveIcon aria-hidden /> : <ArchiveRestoreIcon aria-hidden />}
              {plan.is_active ? 'Retire' : 'Restore'}
              <span className="sr-only"> {name}</span>
            </Button>
          )}
        </div>
      </article>
    </li>
  );
}

function PlanCardSkeleton() {
  return (
    <div className={CARD}>
      <div className={cn(HEADER, 'bg-muted/50')}>
        <Skeleton className="h-7 w-28" />
        <div>
          <Skeleton className="h-10 w-36" />
          <div className="flex h-5 items-center">
            <Skeleton className="h-3.5 w-32" />
          </div>
        </div>
      </div>
      <div className={BODY}>
        <div className="flex h-12 flex-col justify-center gap-2">
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-2/3" />
        </div>
        <div className={FACTS}>
          {['w-8', 'w-16', 'w-8', 'w-20'].map((width, index) => (
            <div key={index} className={FACT}>
              <Skeleton className="h-3.5 w-24" />
              <Skeleton className={cn('h-3.5', width)} />
            </div>
          ))}
        </div>
      </div>
      <div className={FOOTER}>
        <Skeleton className="h-11 rounded-full" />
        <Skeleton className="h-11 rounded-full" />
      </div>
    </div>
  );
}

/** The plans screen below its header while it loads: the two pills and a row of cards. */
export function PlansSkeleton() {
  return (
    <div className="@container flex flex-col gap-6">
      <div className="flex gap-2">
        <Skeleton className="h-11 w-32 rounded-full" />
        <Skeleton className="h-11 w-32 rounded-full" />
      </div>
      <div className={PLAN_GRID}>
        {Array.from({ length: 4 }, (_, index) => (
          <PlanCardSkeleton key={index} />
        ))}
      </div>
    </div>
  );
}
