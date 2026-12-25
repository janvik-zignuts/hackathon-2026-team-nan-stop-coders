import type { Metadata } from 'next';
import Link from 'next/link';

import { EmptyState } from '@/components/emptyState';
import { PageHeader } from '@/components/pageHeader';
import { Button } from '@/components/ui/button';
import { Can } from '@/lib/rbac/can';

export const metadata: Metadata = { title: 'Jobs' };

// Placeholder: access rules work, the module itself is not built yet.
export default function JobsPage() {
  return (
    <>
      <PageHeader
        title="Jobs"
        description="Open roles in your organisation."
        actions={
          <Can permissions={['campaigns.create']}>
            <Button size="lg" nativeButton={false} render={<Link href="/jobs/new" />}>
              New job
            </Button>
          </Can>
        }
      />
      <EmptyState title="Not built yet" description="Jobs will be listed here." />
    </>
  );
}
