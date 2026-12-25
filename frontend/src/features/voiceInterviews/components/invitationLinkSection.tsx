'use client';

import { AsyncContent } from '@/components/asyncContent';
import { Skeleton } from '@/components/ui/skeleton';

import { useInvitationLink } from '../api/hooks/useInvitationLink';
import { LinkFields } from './linkFields';

type InvitationLinkSectionProps = { applicationId: string; invitationId: string };

/** The link again, so the team can send it as often as needed. Only for people who may invite: the API refuses others. */
export function InvitationLinkSection({ applicationId, invitationId }: InvitationLinkSectionProps) {
  const result = useInvitationLink(applicationId, invitationId);
  return (
    <AsyncContent
      data={result.data}
      error={result.error && { message: 'We could not load the interview link. The candidate can still use it.' }}
      onRetry={() => void result.refetch()}
      loadingLabel="Loading the interview link…"
      skeleton={<Skeleton className="h-40 rounded-xl motion-reduce:animate-none" />}
    >
      {({ link, unavailable_reason }) => {
        if (link)
          return (
            <>
              <LinkFields link={link} />
              <p className="text-sm text-muted-foreground">
                We do not send an email. Send the link only to the candidate: whoever has it can take the interview.
              </p>
            </>
          );
        if (unavailable_reason === 'not_recoverable')
          return (
            <p className="text-muted-foreground">
              We cannot show this link again, but the candidate can still use it. To see a link here, create a new one.
              The old link then stops working.
            </p>
          );
        // Withdrawn or closed a moment ago. The details above say so when they load again.
        return null;
      }}
    </AsyncContent>
  );
}
