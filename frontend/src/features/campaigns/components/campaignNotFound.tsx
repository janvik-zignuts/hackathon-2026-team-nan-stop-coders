import { MegaphoneIcon } from 'lucide-react';
import Link from 'next/link';

import { EmptyState } from '@/components/emptyState';
import { Button } from '@/components/ui/button';
import { ApiError } from '@/lib/api/errors';

/** 404, or 422 for an address that is not an ID. Asking again cannot help. */
export const isMissingCampaign = (error: Error | null) =>
  error instanceof ApiError && (error.status === 404 || error.status === 422);

export function CampaignNotFound() {
  return (
    <EmptyState
      icon={<MegaphoneIcon />}
      title="Campaign not found"
      description="It may have been removed, or you may not be a reviewer of it."
      actions={
        <Button nativeButton={false} render={<Link href="/campaigns" />}>
          See all campaigns
        </Button>
      }
    />
  );
}
