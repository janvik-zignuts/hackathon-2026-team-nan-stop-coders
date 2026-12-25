import type { Metadata } from 'next';
import Link from 'next/link';

import { ComingSoon } from '@/components/comingSoon';
import { Button } from '@/components/ui/button';
import { Can } from '@/lib/rbac/can';

export const metadata: Metadata = { title: 'Candidate' };

export default function CandidatePage() {
  return (
    <ComingSoon
      title="Candidate"
      backLink={{ href: '/candidates', label: 'Back to candidates' }}
      description="Profiles of people added without a campaign will open here. People in a campaign already have theirs."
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
