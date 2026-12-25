'use client';

import { PlusIcon } from 'lucide-react';
import Link from 'next/link';

import { PageHeader } from '@/components/pageHeader';
import { Button } from '@/components/ui/button';
import { Can } from '@/lib/rbac/can';

import { CREATE_RULE } from '../access';

export function CreateCampaignButton() {
  return (
    <Can {...CREATE_RULE}>
      <Button nativeButton={false} render={<Link href="/campaigns/new" />}>
        <PlusIcon aria-hidden />
        Create a campaign
      </Button>
    </Can>
  );
}

export function CampaignListHeader() {
  return (
    <PageHeader
      title="Campaigns"
      description="Hire for one or more positions with one link to apply."
      actions={<CreateCampaignButton />}
    />
  );
}
