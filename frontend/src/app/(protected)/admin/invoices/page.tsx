import type { Metadata } from 'next';
import { Suspense } from 'react';

import { InvoicesHeader } from '@/features/payments/components/billingHeaders';
import { InvoicesSection } from '@/features/payments/components/invoicesSection';
import { InvoicesTableSkeleton } from '@/features/payments/components/invoicesTableView';

export const metadata: Metadata = { title: 'Invoices' };

export default function AdminInvoicesPage() {
  return (
    // The open invoice and page number are read from the URL.
    <Suspense
      fallback={
        <>
          <InvoicesHeader />
          <InvoicesTableSkeleton />
        </>
      }
    >
      <InvoicesSection />
    </Suspense>
  );
}
