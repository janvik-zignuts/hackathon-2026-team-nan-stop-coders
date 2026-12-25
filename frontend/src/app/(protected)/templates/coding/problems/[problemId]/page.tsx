import type { Metadata } from 'next';

import { ComingSoon } from '@/components/comingSoon';
import { RouteGuard } from '@/lib/rbac/routeGuard';

export const metadata: Metadata = { title: 'Edit a problem' };

export default function EditProblemPage() {
  return (
    <RouteGuard rule={{ permissions: ['templates.update'] }}>
      <ComingSoon
        title="Edit a problem"
        backLink={{ href: '/templates/coding', label: 'Back to coding problems' }}
        description="You will change your coding problems here."
      />
    </RouteGuard>
  );
}
