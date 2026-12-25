import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { Suspense } from 'react';

import { FiltersSkeleton } from '@/components/skeletons';
import { UsersHeader } from '@/features/platformUsers/components/usersHeader';
import { UsersSection } from '@/features/platformUsers/components/usersSection';
import { UsersTableSkeleton } from '@/features/platformUsers/components/usersTableView';
import { isHiddenPage } from '@/lib/rbac/hiddenPages';

export const metadata: Metadata = { title: 'Users' };

export default function AdminUsersPage() {
  if (isHiddenPage('/admin/users')) notFound();

  return (
    // Filters and the page number are read from the URL.
    <Suspense
      fallback={
        <>
          <UsersHeader />
          <div className="flex flex-col gap-4">
            <FiltersSkeleton fields={2} />
            <UsersTableSkeleton />
          </div>
        </>
      }
    >
      <UsersSection />
    </Suspense>
  );
}
