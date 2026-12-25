import type { Metadata } from 'next';

import { EmptyState } from '@/components/emptyState';
import { PageHeader } from '@/components/pageHeader';

export const metadata: Metadata = { title: 'Organisations' };

// Placeholder: access rules work, the module itself is not built yet.
export default function AdminOrganisationsPage() {
  return (
    <>
      <PageHeader title="Organisations" description="Organisations on the platform." />
      <EmptyState title="Not built yet" description="Organisations will be listed here." />
    </>
  );
}
