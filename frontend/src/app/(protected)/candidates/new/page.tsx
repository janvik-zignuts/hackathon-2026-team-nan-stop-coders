import type { Metadata } from 'next';
import Link from 'next/link';

import { ComingSoon } from '@/components/comingSoon';
import { Button } from '@/components/ui/button';
import { Can } from '@/lib/rbac/can';

export const metadata: Metadata = { title: 'Add a candidate' };

export default function NewCandidatePage() {
  return (
    <ComingSoon
      title="Add a candidate"
      backLink={{ href: '/candidates', label: 'Back to candidates' }}
      description="You will add people to a job without a campaign here. Until then, add them in a campaign."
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
