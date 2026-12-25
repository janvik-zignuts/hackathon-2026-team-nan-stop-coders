import type { Metadata } from 'next';

import { PageHeader } from '@/components/pageHeader';
import { AccessSummary } from '@/features/auth/components/accessSummary';

export const metadata: Metadata = { title: 'Platform overview' };

export default function AdminPage() {
  return (
    <>
      <PageHeader title="Platform overview" description="Manage Verviq AI itself." />
      <AccessSummary />
    </>
  );
}
