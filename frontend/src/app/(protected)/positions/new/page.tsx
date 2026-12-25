import type { Metadata } from 'next';
import Link from 'next/link';

import { ComingSoon } from '@/components/comingSoon';
import { Button } from '@/components/ui/button';
import { Can } from '@/lib/rbac/can';

export const metadata: Metadata = { title: 'Create a position' };

export default function NewJobPage() {
  return (
    <ComingSoon
      title="Create a position"
      backLink={{ href: '/positions', label: 'Back to positions' }}
      description="You will create a position without a campaign here. Until then, add the job in a campaign."
      actions={
        <Can permissions={['campaigns.create']}>
          <Button variant="outline" nativeButton={false} render={<Link href="/campaigns/new" />}>
            Create a campaign
          </Button>
        </Can>
      }
    />
  );
}
