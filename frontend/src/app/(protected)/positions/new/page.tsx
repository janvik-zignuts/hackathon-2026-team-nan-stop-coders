import type { Metadata } from 'next';
import { Suspense } from 'react';

import { PageHeader } from '@/components/pageHeader';
import { JobFormSection } from '@/features/jobs/components/jobFormSection';

export const metadata: Metadata = { title: 'Create a position' };

export default function NewJobPage() {
  return (
    <>
      <PageHeader
        title="Create a position"
        description="Tell us the role. We read the job description and suggest what to assess."
      />
      {/* The draft to continue is read from the URL. */}
      <Suspense fallback={<p role="status">Loading the form…</p>}>
        <JobFormSection />
      </Suspense>
    </>
  );
}
