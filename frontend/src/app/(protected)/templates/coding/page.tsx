import type { Metadata } from 'next';
import { PlusIcon } from 'lucide-react';
import Link from 'next/link';
import { Suspense } from 'react';

import { PageHeader } from '@/components/pageHeader';
import { Button } from '@/components/ui/button';
import { ProblemLibrarySection } from '@/features/codingTests/components/problemLibrarySection';
import { Can } from '@/lib/rbac/can';
import { RouteGuard } from '@/lib/rbac/routeGuard';

export const metadata: Metadata = { title: 'Coding problems' };

export default function CodingProblemsPage() {
  return (
    <RouteGuard rule={{ permissions: ['templates.update'] }}>
      <PageHeader
        backLink={{ href: '/templates', label: 'Back to the template' }}
        title="Coding problems"
        description="Tick the problems you want. They go into one timed test."
        actions={
          <Can permissions={['templates.create']}>
            <Button variant="outline" nativeButton={false} render={<Link href="/templates/coding/problems/new" />}>
              <PlusIcon aria-hidden />
              Write a problem
            </Button>
          </Can>
        }
      />
      {/* The search and the level are read from the URL. */}
      <Suspense fallback={<p role="status">Loading coding problems…</p>}>
        <ProblemLibrarySection />
      </Suspense>
    </RouteGuard>
  );
}
