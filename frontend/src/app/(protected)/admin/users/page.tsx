import type { Metadata } from 'next';

import { EmptyState } from '@/components/emptyState';
import { PageHeader } from '@/components/pageHeader';

export const metadata: Metadata = { title: 'Platform users' };

// Placeholder: access rules work, the module itself is not built yet.
export default function AdminUsersPage() {
  return (
    <>
      <PageHeader title="Users" description="People in every organisation on the platform." />
      <EmptyState title="Not built yet" description="Users from all organisations will be listed here." />
    </>
  );
}
