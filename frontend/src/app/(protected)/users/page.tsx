import type { Metadata } from 'next';

import { PageHeader } from '@/components/pageHeader';
import { UsersSection } from '@/features/users/components/usersSection';

export const metadata: Metadata = { title: 'Users' };

export default function UsersPage() {
  return (
    <>
      <PageHeader title="Users" description="People in your organisation." />
      <UsersSection />
    </>
  );
}
