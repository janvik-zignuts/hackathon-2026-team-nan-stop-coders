import type { Metadata } from 'next';

import { ComingSoon } from '@/components/comingSoon';
import { RouteGuard } from '@/lib/rbac/routeGuard';

export const metadata: Metadata = { title: 'Write a problem' };

export default function NewProblemPage() {
  return (
    <RouteGuard rule={{ permissions: ['templates.create'] }}>
      <ComingSoon
        title="Write a problem"
        backLink={{ href: '/templates/coding', label: 'Back to coding problems' }}
        description="You will write your own coding problems here."
      />
    </RouteGuard>
  );
}
