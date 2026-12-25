import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { Suspense } from 'react';

import { LoadingRegion } from '@/components/skeletons';
import { InterviewersSkeleton } from '@/features/interviewers/components/interviewersSkeleton';
import { Skeleton } from '@/components/ui/skeleton';
import { InterviewersHeader } from '@/features/interviewers/components/interviewersHeader';
import { InterviewersSection } from '@/features/interviewers/components/interviewersSection';
import { isHiddenPage } from '@/lib/rbac/hiddenPages';

export const metadata: Metadata = { title: 'AI interviewers' };

export default function AdminInterviewersPage() {
  if (isHiddenPage('/admin/interviewers')) notFound();

  return (
    // The open interviewer is read from the URL.
    <Suspense
      fallback={
        <>
          <InterviewersHeader actions={<Skeleton className="h-11 w-40 rounded-full" />} />
          <LoadingRegion label="Loading interviewers…">
            <InterviewersSkeleton />
          </LoadingRegion>
        </>
      }
    >
      <InterviewersSection />
    </Suspense>
  );
}
