import type { Metadata } from 'next';

import { ComingSoon } from '@/components/comingSoon';
import { RouteGuard } from '@/lib/rbac/routeGuard';

export const metadata: Metadata = { title: 'Edit candidate' };

export default function EditCandidatePage() {
  return (
    <RouteGuard rule={{ permissions: ['candidates.update'] }}>
      <ComingSoon
        title="Edit candidate"
        backLink={{ href: '/candidates', label: 'Back to candidates' }}
        description="You will change the details of a candidate here."
      />
    </RouteGuard>
  );
}
