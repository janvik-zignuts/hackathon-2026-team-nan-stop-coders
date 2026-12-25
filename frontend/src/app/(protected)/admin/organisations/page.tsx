import type { Metadata } from 'next';
import { Suspense } from 'react';

import { OrganisationsHeader } from '@/features/organisations/components/organisationsHeader';
import { OrganisationsSection } from '@/features/organisations/components/organisationsSection';
import { OrganisationsTableSkeleton } from '@/features/organisations/components/organisationsTableView';

export const metadata: Metadata = { title: 'Organisations' };

export default function AdminOrganisationsPage() {
  return (
    // Filters and the page number are read from the URL.
    <Suspense
      fallback={
        <>
          <OrganisationsHeader />
          <OrganisationsTableSkeleton />
        </>
      }
    >
      <OrganisationsSection />
    </Suspense>
  );
}
