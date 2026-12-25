import type { Metadata } from 'next';
import { PlusIcon } from 'lucide-react';
import Link from 'next/link';
import { Suspense } from 'react';

import { PageHeader } from '@/components/pageHeader';
import { Button } from '@/components/ui/button';
import { JobListSection } from '@/features/jobs/components/jobListSection';
import { Can } from '@/lib/rbac/can';

export const metadata: Metadata = { title: 'Positions' };

export default function JobsPage() {
  return (
    <>
      <PageHeader
        title="Positions"
        description="The jobs you hire for, and how many people are in progress."
        actions={
          <Can permissions={['campaigns.create']}>
            <Button nativeButton={false} render={<Link href="/campaigns/new" />}>
              <PlusIcon aria-hidden />
              Create a campaign
            </Button>
          </Can>
        }
      />
      {/* The status and the page are read from the URL. */}
      <Suspense fallback={<p role="status">Loading positions…</p>}>
        <JobListSection />
      </Suspense>
    </>
  );
}
