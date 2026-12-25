import type { Metadata } from 'next';
import Link from 'next/link';

import { ComingSoon } from '@/components/comingSoon';
import { Button } from '@/components/ui/button';
import { Can } from '@/lib/rbac/can';

export const metadata: Metadata = { title: 'Report' };

export default function ReportPage() {
  return (
    <ComingSoon
      title="Report"
      backLink={{ href: '/candidates', label: 'Back to candidates' }}
      description="Full reports will open here. Until then, the score and answers are on the profile in the campaign."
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
