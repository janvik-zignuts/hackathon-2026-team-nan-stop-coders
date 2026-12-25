import type { Metadata } from 'next';
import { Suspense } from 'react';

import { PageHeader } from '@/components/pageHeader';
import { UsersSection } from '@/features/users/components/usersSection';

export const metadata: Metadata = { title: 'Users' };

export default function UsersPage() {
  return (
    <>
      <PageHeader title="Users" description="People in your organisation." />
      {/* The page number is read from the URL. */}
      <Suspense fallback={<p role="status">Loading users…</p>}>
        <UsersSection />
      </Suspense>
    </>
  );
}
