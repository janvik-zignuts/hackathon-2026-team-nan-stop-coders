import type { Metadata } from 'next';
import { Suspense } from 'react';

import { ConfirmingPaymentView } from '@/features/payments/components/owner/confirmingPaymentView';
import { PaidSection } from '@/features/payments/components/owner/paidSection';

export const metadata: Metadata = { title: 'Your payment' };

export default function PaidPage({ searchParams }: PageProps<'/billing/paid'>) {
  return (
    <Suspense fallback={<ConfirmingPaymentView />}>
      <PaidEntry searchParams={searchParams} />
    </Suspense>
  );
}

async function PaidEntry({ searchParams }: Pick<PageProps<'/billing/paid'>, 'searchParams'>) {
  const { order } = await searchParams;
  return <PaidSection orderId={typeof order === 'string' ? order : ''} />;
}
