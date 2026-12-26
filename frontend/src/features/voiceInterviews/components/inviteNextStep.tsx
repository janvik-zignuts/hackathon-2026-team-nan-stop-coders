import { ArrowRightIcon } from 'lucide-react';
import Link from 'next/link';

import { Button } from '@/components/ui/button';
import { getOpeningPath } from '@/lib/openingPath';
import { usePermissions } from '@/lib/rbac/usePermissions';

import type { HiringState } from '../types';

/** For a person without rounds: what is still missing before there can be a link, with the way there. */
export function InviteNextStep({ hiring: { jobId } }: { hiring: HiringState }) {
  const { canAccess } = usePermissions();
  return (
    <>
      <p>
        <strong>Next: prepare the rounds.</strong> The opening needs an interview round before this person can get a
        link. Add it and finalise the opening.
      </p>
      {jobId && canAccess({ module: 'campaigns', permissions: ['campaigns.update'] }) && (
        <Button nativeButton={false} render={<Link href={getOpeningPath(jobId, 'rounds')} />}>
          Set up the rounds
          <ArrowRightIcon aria-hidden />
        </Button>
      )}
    </>
  );
}
