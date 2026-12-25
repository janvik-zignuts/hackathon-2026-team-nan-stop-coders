import type { Metadata } from 'next';
import { Suspense } from 'react';

import { FiltersSkeleton } from '@/components/skeletons';
import { TransactionsHeader } from '@/features/payments/components/billingHeaders';
import { TransactionsSection } from '@/features/payments/components/transactionsSection';
import { TransactionsTableSkeleton } from '@/features/payments/components/transactionsTableView';

export const metadata: Metadata = { title: 'Transaction history' };

export default function AdminTransactionsPage() {
  return (
    // The search and page number are read from the URL.
    <Suspense
      fallback={
        <>
          <TransactionsHeader />
          <FiltersSkeleton fields={1} />
          <TransactionsTableSkeleton />
        </>
      }
    >
      <TransactionsSection />
    </Suspense>
  );
}
