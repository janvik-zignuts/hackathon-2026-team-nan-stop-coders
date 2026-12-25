import type { Metadata } from 'next';
import { Suspense } from 'react';

import { OrganisationSection } from '@/features/organisation/components/organisationSection';
import { UsersSection } from '@/features/users/components/usersSection';
import { UsersTableView } from '@/features/users/components/usersTableView';
import { Can } from '@/lib/rbac/can';

export const metadata: Metadata = { title: 'Organisation' };

export default function OrganisationPage() {
  return (
    <OrganisationSection
      team={
        <Can permissions={['team.read']}>
          {/* The page number is read from the URL. */}
          <Suspense fallback={<UsersTableView members={undefined} isPending />}>
            <UsersSection />
          </Suspense>
        </Can>
      }
    />
  );
}
