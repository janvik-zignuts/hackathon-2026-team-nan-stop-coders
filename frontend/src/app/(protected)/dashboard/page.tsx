import type { Metadata } from 'next';

import { PageHeader } from '@/components/pageHeader';
import { AccessSummary } from '@/features/auth/components/accessSummary';

export const metadata: Metadata = { title: 'Dashboard' };

export default function DashboardPage() {
  return (
    <>
      <PageHeader title="Dashboard" description="Your organisation at a glance." />
      <AccessSummary />
    </>
  );
}
