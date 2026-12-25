import type { Metadata } from 'next';
import Link from 'next/link';

import { ComingSoon } from '@/components/comingSoon';
import { Button } from '@/components/ui/button';
import { Can } from '@/lib/rbac/can';

export const metadata: Metadata = { title: 'Compare candidates' };

export default function ComparePage() {
  return (
    <ComingSoon
      title="Compare candidates"
      description="You will compare people for the same job side by side here. Until then, open a campaign to see their scores."
      actions={
        <Can anyPermission={['campaigns.read', 'candidates.review']}>
          <Button variant="outline" nativeButton={false} render={<Link href="/campaigns" />}>
            See campaigns
          </Button>
        </Can>
      }
    />
  );
}
