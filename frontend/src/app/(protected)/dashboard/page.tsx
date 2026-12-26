import type { Metadata } from 'next';
import { Suspense } from 'react';

import { HomeActionsSection } from '@/features/campaignOps/components/homeActionsSection';
import { DashboardSection } from '@/features/dashboard/components/dashboardSection';
import { CreditsNoticeSection } from '@/features/payments/components/owner/creditsNoticeSection';

export const metadata: Metadata = { title: 'Dashboard' };

export default function DashboardPage() {
  return (
    // The filters are read from the URL.
    <Suspense fallback={<p role="status">Loading your dashboard…</p>}>
      <DashboardSection allWaiting={<HomeActionsSection />} creditsNotice={<CreditsNoticeSection />} />
    </Suspense>
  );
}
