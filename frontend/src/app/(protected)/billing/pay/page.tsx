import type { Metadata } from 'next';

import { PayOrderSection } from '@/features/payments/components/owner/payOrderSection';

export const metadata: Metadata = { title: 'Pay for your order' };

export default function PayOrderPage() {
  return <PayOrderSection />;
}
