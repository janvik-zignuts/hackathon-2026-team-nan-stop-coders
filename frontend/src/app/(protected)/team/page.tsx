import type { Metadata } from 'next';
import { Suspense } from 'react';

import { LoadingRegion } from '@/components/skeletons';
import { Skeleton } from '@/components/ui/skeleton';
import { TeamSection } from '@/features/users/components/teamSection';

export const metadata: Metadata = { title: 'Team & roles' };

export default function TeamPage() {
  return (
    // The tab and page number are read from the URL.
    <Suspense
      fallback={
        <LoadingRegion label="Loading your team…">
          <Skeleton className="h-64 rounded-xl" />
        </LoadingRegion>
      }
    >
      <TeamSection />
    </Suspense>
  );
}
