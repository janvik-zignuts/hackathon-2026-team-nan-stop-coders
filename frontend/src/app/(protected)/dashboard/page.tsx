import type { Metadata } from 'next';
import { Suspense } from 'react';

import { HomeActionsSection } from '@/features/campaigns/components/homeActionsSection';
import { DashboardSection } from '@/features/dashboard/components/dashboardSection';

export const metadata: Metadata = { title: 'Dashboard' };

export default function DashboardPage() {
  return (
    // The filters are read from the URL.
    <Suspense fallback={<p role="status">Loading your dashboard…</p>}>
      <DashboardSection allWaiting={<HomeActionsSection />} />
    </Suspense>
  );
}
