import { ArrowRightIcon } from 'lucide-react';
import Link from 'next/link';

import { Button } from '@/components/ui/button';
import { getOpeningPath } from '@/lib/openingPath';
import { usePermissions } from '@/lib/rbac/usePermissions';

import type { HiringState } from '../types';

type InviteNextStepProps = { applicationId: string; hiring: HiringState };

/** What is still missing before the person has an interview link, with the way there. */
export function InviteNextStep({ applicationId, hiring }: InviteNextStepProps) {
  const { canAccess } = usePermissions();
  const { jobId, campaignId, isInInterview } = hiring;

  if (!campaignId) {
    return (
      <>
        <p>
          <strong>Next: prepare the rounds.</strong> The opening needs an interview round before this person can get a
          link. Add it and finalise the opening.
        </p>
        {jobId && canAccess({ module: 'campaigns', permissions: ['campaigns.update'] }) && (
          <StepButton href={getOpeningPath(jobId, 'rounds')}>Set up the rounds</StepButton>
        )}
      </>
    );
  }

  return (
    <>
      <p>
        <strong>{isInInterview ? 'Next: offer an interview time.' : 'Next: move this person to the interview.'}</strong>{' '}
        The link is ready as soon as the interview has a time.
      </p>
      {canAccess({ anyPermission: ['campaigns.read', 'candidates.review'] }) && (
        <StepButton href={`/campaigns/${campaignId}/candidates/${applicationId}`}>
          {isInInterview ? 'Offer a time' : 'Open their rounds'}
        </StepButton>
      )}
    </>
  );
}

function StepButton({ href, children }: { href: string; children: string }) {
  return (
    <Button nativeButton={false} render={<Link href={href} />}>
      {children}
      <ArrowRightIcon aria-hidden />
    </Button>
  );
}
