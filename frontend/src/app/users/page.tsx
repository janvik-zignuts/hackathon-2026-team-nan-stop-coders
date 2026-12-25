import type { Metadata } from 'next';

import { UsersSection } from '@/features/users/components/usersSection';

export const metadata: Metadata = { title: 'Users' };

export default function UsersPage() {
  return (
    <main className="mx-auto flex max-w-3xl flex-col gap-6 p-4">
      <h1 className="text-2xl font-semibold">Users</h1>
      <UsersSection />
    </main>
  );
}
