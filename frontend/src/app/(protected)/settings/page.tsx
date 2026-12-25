import type { Metadata } from 'next';

import { EmptyState } from '@/components/emptyState';
import { PageHeader } from '@/components/pageHeader';

export const metadata: Metadata = { title: 'Settings' };

// Placeholder: access rules work, the module itself is not built yet.
export default function SettingsPage() {
  return (
    <>
      <PageHeader title="Settings" description="Your organisation's profile." />
      <EmptyState title="Not built yet" description="Organisation settings will be here." />
    </>
  );
}
