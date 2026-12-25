import type { Metadata } from 'next';
import Link from 'next/link';

import { ComingSoon } from '@/components/comingSoon';
import { Button } from '@/components/ui/button';
import { Can } from '@/lib/rbac/can';

export const metadata: Metadata = { title: 'Templates' };

export default function TemplatesPage() {
  return (
    <ComingSoon
      title="Templates"
      description="You will prepare interviews to use again here. Until then, start a campaign from a ready-made set of steps."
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
