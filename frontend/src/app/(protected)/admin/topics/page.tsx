import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { Suspense } from 'react';

import { FiltersSkeleton, LoadingRegion } from '@/components/skeletons';
import { Skeleton } from '@/components/ui/skeleton';
import { TopicsHeader } from '@/features/topics/components/topicsHeader';
import { TopicsSkeleton } from '@/features/topics/components/topicsSkeleton';
import { TopicsSection } from '@/features/topics/components/topicsSection';
import { isHiddenPage } from '@/lib/rbac/hiddenPages';

export const metadata: Metadata = { title: 'Discussion topics' };

export default function AdminTopicsPage() {
  if (isHiddenPage('/admin/topics')) notFound();

  return (
    // Filters and the page number are read from the URL.
    <Suspense
      fallback={
        <>
          <TopicsHeader actions={<Skeleton className="h-11 w-32 rounded-full" />} />
          <LoadingRegion label="Loading topics…">
            <FiltersSkeleton fields={3} />
            <TopicsSkeleton />
          </LoadingRegion>
        </>
      }
    >
      <TopicsSection />
    </Suspense>
  );
}
