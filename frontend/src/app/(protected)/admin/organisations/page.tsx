import type { Metadata } from 'next';
import { Suspense } from 'react';

import { FiltersSkeleton } from '@/components/skeletons';
import { Skeleton } from '@/components/ui/skeleton';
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
          {/* The invite banner. */}
          <Skeleton className="h-28 rounded-xl" />
          <div className="flex flex-col gap-4">
            <FiltersSkeleton />
            <OrganisationsTableSkeleton />
          </div>
        </>
      }
    >
      <OrganisationsSection />
    </Suspense>
  );
}
