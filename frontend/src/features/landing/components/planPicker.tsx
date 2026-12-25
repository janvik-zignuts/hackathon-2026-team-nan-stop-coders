'use client';

import Link from 'next/link';

import { AsyncContent } from '@/components/asyncContent';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { usePublicPlans } from '@/lib/platform/publicPlans';

import { PlanChooser } from './planChooser';
import { PLAN_GRID } from './planGrid';

/** The plans that can be bought now, from the API. */
export function PlanPicker() {
  const { data, error, refetch } = usePublicPlans();

  return (
    <>
      {/* The plans are loaded in the browser. */}
      <noscript>
        <p className="text-center font-bold">Turn on JavaScript to see the plans and their prices.</p>
      </noscript>
      <AsyncContent
        data={data?.items}
        error={error}
        onRetry={() => void refetch()}
        loadingLabel="Loading plans…"
        skeleton={<PlansSkeleton />}
      >
        {(plans) => (plans.length > 0 ? <PlanChooser plans={plans} /> : <NoPlans />)}
      </AsyncContent>
    </>
  );
}

function NoPlans() {
  return (
    <div className="mx-auto flex max-w-160 flex-col items-center gap-4 rounded-xl bg-background p-6 text-center md:p-8">
      <p className="text-lg font-bold">There are no plans to choose from right now.</p>
      <p>You can still register your organisation and choose a plan later.</p>
      <Button nativeButton={false} render={<Link href="/register" />}>
        Register your organisation
      </Button>
    </div>
  );
}

function PlansSkeleton() {
  return (
    <>
      <div className="mx-auto flex w-full max-w-180 flex-col gap-5 rounded-xl bg-background p-5 md:p-8">
        <div className="flex items-center justify-between gap-3">
          <Skeleton className="h-6 w-48" />
          <Skeleton className="h-11 w-20 rounded-full" />
        </div>
        <Skeleton className="h-3 rounded-full" />
        <Skeleton className="h-6 w-3/4 self-center" />
      </div>
      <div className={PLAN_GRID}>
        {Array.from({ length: 4 }, (_, index) => (
          <div key={index} className="flex flex-col gap-5 rounded-xl bg-background p-6">
            <Skeleton className="h-9 w-24 rounded-full" />
            <Skeleton className="h-12 w-36" />
            <Skeleton className="h-12" />
            <Skeleton className="h-28" />
            <Skeleton className="h-11 rounded-full" />
          </div>
        ))}
      </div>
    </>
  );
}
