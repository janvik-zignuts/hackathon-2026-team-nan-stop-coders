import type { Metadata } from 'next';
import Link from 'next/link';

import { ComingSoon } from '@/components/comingSoon';
import { Button } from '@/components/ui/button';
import { Can } from '@/lib/rbac/can';
import { RouteGuard } from '@/lib/rbac/routeGuard';

export const metadata: Metadata = { title: 'Coding problems' };

export default function CodingProblemsPage() {
  return (
    <RouteGuard rule={{ permissions: ['templates.update'] }}>
      <ComingSoon
        title="Coding problems"
        backLink={{ href: '/templates', label: 'Back to templates' }}
        description="You will keep your coding problems here. Until then, add code questions to the test of a campaign."
        actions={
          <Can anyPermission={['campaigns.read', 'candidates.review']}>
            <Button variant="outline" nativeButton={false} render={<Link href="/campaigns" />}>
              See campaigns
            </Button>
          </Can>
        }
      />
    </RouteGuard>
  );
}
