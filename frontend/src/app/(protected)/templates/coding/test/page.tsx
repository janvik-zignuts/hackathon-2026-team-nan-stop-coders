import type { Metadata } from 'next';

import { ComingSoon } from '@/components/comingSoon';
import { RouteGuard } from '@/lib/rbac/routeGuard';

export const metadata: Metadata = { title: 'Set up a coding test' };

export default function CodingTestPage() {
  return (
    <RouteGuard rule={{ permissions: ['templates.update'] }}>
      <ComingSoon
        title="Set up a coding test"
        backLink={{ href: '/templates/coding', label: 'Back to coding problems' }}
        description="You will put coding problems into one timed test here."
      />
    </RouteGuard>
  );
}
