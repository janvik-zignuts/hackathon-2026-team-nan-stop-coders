import type { Metadata } from 'next';
import { Suspense } from 'react';

import { FiltersSkeleton } from '@/components/skeletons';
import { OrdersTableSkeleton } from '@/features/payments/components/ordersTableView';
import { PaymentsHeader } from '@/features/payments/components/paymentsHeader';
import { PaymentsSection } from '@/features/payments/components/paymentsSection';

export const metadata: Metadata = { title: 'Payments' };

export default function AdminPaymentsPage() {
  return (
    // The section, filters and page number are read from the URL.
    <Suspense
      fallback={
        <>
          <PaymentsHeader />
          <div className="flex flex-col gap-4">
            <FiltersSkeleton fields={3} />
            <OrdersTableSkeleton />
          </div>
        </>
      }
    >
      <PaymentsSection />
    </Suspense>
  );
}
