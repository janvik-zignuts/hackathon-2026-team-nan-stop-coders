import type { Metadata } from 'next';

import { DashboardSection } from '@/features/dashboard/components/dashboardSection';

export const metadata: Metadata = { title: 'Dashboard' };

export default function DashboardPage() {
  return <DashboardSection />;
}
