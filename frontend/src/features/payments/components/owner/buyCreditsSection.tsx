'use client';

import { LoaderCircleIcon, PackageIcon } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { Note } from '@/components/note';
import { PageHeader } from '@/components/pageHeader';
import { Panel } from '@/components/panel';
import { PanelSkeleton } from '@/components/skeletons';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { formatMoney } from '@/lib/platform/money';
import type { PublicPlan } from '@/lib/platform/publicPlans';

import { useBuyablePlans } from '../../api/hooks/useBuyablePlans';
import { useCreateOrder } from '../../api/hooks/useCreateOrder';
import { useOwnBilling } from '../../api/hooks/useOwnBilling';
import { formatCredits } from '../../display';
import type { BillingOverview } from '../../types';
import { OpenOrderNotice } from './openOrderNotice';
import { PlanOption } from './planOption';

const PLAN_GRID = 'grid gap-4 @2xl:grid-cols-2 @4xl:grid-cols-3';

function PlansSkeleton() {
  return (
    <div className="@container">
      <div className={PLAN_GRID}>
        {[0, 1, 2].map((index) => (
          <PanelSkeleton key={index} rows={4} />
        ))}
      </div>
    </div>
  );
}

function PlanChoice({ plans, billing }: { plans: PublicPlan[]; billing: BillingOverview }) {
  const router = useRouter();
  const createOrder = useCreateOrder();
  const [chosenCode, setChosenCode] = useState<string | null>(null);
  // Until something is chosen: the plan they have now, or the first one.
  const chosen =
    plans.find(({ code }) => code === (chosenCode ?? billing.plan?.code)) ?? (plans[0] as PublicPlan | undefined);

  if (!chosen) {
    return (
      <EmptyState
        icon={<PackageIcon />}
        title="No plans to buy right now"
        description="Please contact Verviq to add credits."
      />
    );
  }

  const { name, included_credits, price_minor, tax_percent, tax_minor, total_minor, currency } = chosen;
  const isBusy = createOrder.isPending || createOrder.isSuccess; // the next page is on its way

  return (
    <div className="flex flex-col gap-8">
      <fieldset disabled={isBusy} className="@container min-w-0">
        <legend className="sr-only">Choose a plan</legend>
        <div className={PLAN_GRID}>
          {plans.map((plan, index) => (
            <PlanOption
              key={plan.code}
              plan={plan}
              index={index}
              isSelected={plan.code === chosen.code}
              onSelect={() => setChosenCode(plan.code)}
            />
          ))}
        </div>
        <p className="mt-4 text-muted-foreground">
          {tax_percent > 0 && 'Prices are before GST. '}A plan does not renew by itself.
        </p>
      </fieldset>

      {billing.open_order && !isBusy && (
        <Note>
          You have an unpaid order for {billing.open_order.plan_name}. Continuing cancels it and makes a new one.
        </Note>
      )}

      {createOrder.error && (
        <Alert variant="destructive">
          <AlertDescription>{createOrder.error.message}</AlertDescription>
        </Alert>
      )}

      <Panel aria-label="Your order" className="flex-row flex-wrap items-center justify-between gap-5">
        <div className="min-w-0 space-y-1">
          <p className="text-lg font-bold wrap-break-word">
            {name}, {formatCredits(included_credits)}
          </p>
          <p className="text-muted-foreground tabular-nums">
            {formatMoney(price_minor, currency)}
            {tax_percent > 0 && ` and ${formatMoney(tax_minor, currency)} GST`}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
          <p role="status">
            <span className="sr-only">Total to pay </span>
            <strong className="text-3xl tabular-nums">{formatMoney(total_minor, currency)}</strong>
          </p>
          <Button
            type="button"
            disabled={isBusy}
            aria-busy={isBusy}
            onClick={() => createOrder.mutate(chosen.code, { onSuccess: () => router.push('/billing/pay') })}
          >
            {isBusy && <LoaderCircleIcon aria-hidden className="animate-spin motion-reduce:animate-none" />}
            Continue to payment
          </Button>
        </div>
      </Panel>
    </div>
  );
}

export function BuyCreditsSection() {
  const billing = useOwnBilling();
  const plans = useBuyablePlans();
  const left = billing.data?.credits_left;

  return (
    <>
      <PageHeader
        title="Buy credits"
        description={
          left ? `New credits are added to the ${left.toLocaleString('en-IN')} you have.` : 'Choose a plan to start.'
        }
      />
      <AsyncContent
        data={billing.data && plans.data ? { billing: billing.data, plans: plans.data } : undefined}
        error={billing.error ?? plans.error}
        onRetry={() => {
          if (billing.error) void billing.refetch();
          if (plans.error) void plans.refetch();
        }}
        loadingLabel="Loading the plans…"
        skeleton={<PlansSkeleton />}
      >
        {(data) =>
          // The API refuses a new order until the reported transfer is checked.
          data.billing.open_order?.payment_reported_at ? (
            <OpenOrderNotice order={data.billing.open_order} />
          ) : (
            <PlanChoice {...data} />
          )
        }
      </AsyncContent>
    </>
  );
}
