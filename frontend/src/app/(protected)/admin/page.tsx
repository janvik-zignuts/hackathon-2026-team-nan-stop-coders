import type { Metadata } from 'next';

import { PageHeader } from '@/components/pageHeader';
import { OverviewSection } from '@/features/platformOverview/components/overviewSection';

export const metadata: Metadata = { title: 'Dashboard' };

export default function AdminPage() {
  return (
    <>
      <PageHeader title="Dashboard" description="What needs you, and how Verviq AI is doing." />
      <OverviewSection />
    </>
  );
}
