import type { Metadata } from 'next';
import { Suspense } from 'react';

import { FiltersSkeleton } from '@/components/skeletons';
import { AuditHeader } from '@/features/auditLog/components/auditHeader';
import { AuditSection } from '@/features/auditLog/components/auditSection';
import { AuditTableSkeleton } from '@/features/auditLog/components/auditTableView';

export const metadata: Metadata = { title: 'Activity' };

export default function AdminActivityPage() {
  return (
    // Filters and the page number are read from the URL.
    <Suspense
      fallback={
        <>
          <AuditHeader />
          <div className="flex flex-col gap-4">
            <FiltersSkeleton fields={2} />
            <AuditTableSkeleton />
          </div>
        </>
      }
    >
      <AuditSection />
    </Suspense>
  );
}
