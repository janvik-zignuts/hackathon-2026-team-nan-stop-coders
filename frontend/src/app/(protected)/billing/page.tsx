import type { Metadata } from 'next';
import { Suspense } from 'react';

import {
  OwnBillingHeader,
  OwnBillingSection,
  OwnBillingSkeleton,
} from '@/features/payments/components/owner/ownBillingSection';

export const metadata: Metadata = { title: 'Payments' };

export default function BillingPage() {
  return (
    // The open tab, the open invoice and the page numbers of the lists are read from the URL.
    <Suspense
      fallback={
        <>
          <OwnBillingHeader />
          <OwnBillingSkeleton />
        </>
      }
    >
      <OwnBillingSection />
    </Suspense>
  );
}
