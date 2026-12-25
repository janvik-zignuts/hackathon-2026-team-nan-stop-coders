import type { Metadata } from 'next';

import { BuyCreditsSection } from '@/features/payments/components/owner/buyCreditsSection';

export const metadata: Metadata = { title: 'Buy credits' };

export default function BuyCreditsPage() {
  return <BuyCreditsSection />;
}
