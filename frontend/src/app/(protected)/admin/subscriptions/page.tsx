import type { Metadata } from 'next';
import { Suspense } from 'react';

import { FiltersSkeleton } from '@/components/skeletons';
import { SubscriptionsHeader } from '@/features/payments/components/billingHeaders';
import { SubscriptionsSection } from '@/features/payments/components/subscriptionsSection';
import { SubscriptionsTableSkeleton } from '@/features/payments/components/subscriptionsTableView';

export const metadata: Metadata = { title: 'Subscriptions' };

export default function AdminSubscriptionsPage() {
  return (
    // The filters and page number are read from the URL.
    <Suspense
      fallback={
        <>
          <SubscriptionsHeader />
          <FiltersSkeleton />
          <SubscriptionsTableSkeleton />
        </>
      }
    >
      <SubscriptionsSection />
    </Suspense>
  );
}
