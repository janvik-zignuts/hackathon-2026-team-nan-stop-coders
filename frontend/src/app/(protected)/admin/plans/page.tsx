import type { Metadata } from 'next';
import { Suspense } from 'react';

import { LoadingRegion } from '@/components/skeletons';
import { Skeleton } from '@/components/ui/skeleton';
import { PlansSkeleton } from '@/features/plans/components/planCard';
import { PlansHeader } from '@/features/plans/components/plansHeader';
import { PlansSection } from '@/features/plans/components/plansSection';

export const metadata: Metadata = { title: 'Pricing and plans' };

export default function AdminPlansPage() {
  return (
    // Which plans are shown is read from the URL.
    <Suspense
      fallback={
        <>
          <PlansHeader actions={<Skeleton className="h-11 w-40 rounded-full" />} />
          <LoadingRegion label="Loading plans…">
            <PlansSkeleton />
          </LoadingRegion>
        </>
      }
    >
      <PlansSection />
    </Suspense>
  );
}
