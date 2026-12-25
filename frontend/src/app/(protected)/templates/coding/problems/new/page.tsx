import type { Metadata } from 'next';

import { PageHeader } from '@/components/pageHeader';
import { NewProblemSection } from '@/features/codingTests/components/newProblemSection';
import { RouteGuard } from '@/lib/rbac/routeGuard';

export const metadata: Metadata = { title: 'Write a problem' };

export default function NewProblemPage() {
  return (
    <RouteGuard rule={{ permissions: ['templates.create'] }}>
      <PageHeader
        backLink={{ href: '/templates/coding', label: 'Back to coding problems' }}
        title="Write a problem"
        description="Say what to solve, add checks, then prove them with a model answer."
      />
      <NewProblemSection />
    </RouteGuard>
  );
}
