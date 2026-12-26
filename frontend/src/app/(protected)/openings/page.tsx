import type { Metadata } from 'next';
import { PlusIcon } from 'lucide-react';
import Link from 'next/link';
import { Suspense } from 'react';

import { PageHeader } from '@/components/pageHeader';
import { Button } from '@/components/ui/button';
import { JobListSection } from '@/features/jobs/components/jobListSection';
import { Can } from '@/lib/rbac/can';

export const metadata: Metadata = { title: 'Openings' };

export default function JobsPage() {
  return (
    <>
      <PageHeader
        title="Openings"
        description="Prepare an opening once: details, skills, rounds and questions. Then use it in any campaign."
        actions={
          <Can permissions={['campaigns.create']}>
            <Button nativeButton={false} render={<Link href="/openings/new" />}>
              <PlusIcon aria-hidden />
              Create an opening
            </Button>
          </Can>
        }
      />
      {/* The search and status filters are read from the URL. */}
      <Suspense fallback={<p role="status">Loading openings…</p>}>
        <JobListSection />
      </Suspense>
    </>
  );
}
