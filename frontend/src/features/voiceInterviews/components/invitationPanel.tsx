'use client';

import { SendIcon } from 'lucide-react';
import { useId, useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { ConfirmDialog } from '@/components/confirmDialog';
import { KeyValueList } from '@/components/keyValueList';
import { Modal } from '@/components/modal';
import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatDateTime } from '@/lib/formatDate';
import { notify } from '@/lib/notify';
import { plural } from '@/lib/plural';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useHiringState } from '../api/hooks/useHiringState';
import { useInvitation } from '../api/hooks/useInvitation';
import { useInvite } from '../api/hooks/useInvite';
import { useRevokeInvitation } from '../api/hooks/useRevokeInvitation';
import { invitationBadge, RECORDING_MODES } from '../display';
import type { Invitation } from '../types';
import { InvitationLinkSection } from './invitationLinkSection';
import { InviteCreatedView } from './inviteCreatedView';
import { InviteForm } from './inviteForm';
import { InviteNextStep } from './inviteNextStep';

/** The candidate can still use the link, also to come back to an interview that goes on. */
const USABLE_STATES: Invitation['state'][] = ['upcoming', 'open', 'running'];

type InvitationPanelProps = {
  applicationId: string;
  /** Set it where the page knows it. Otherwise the panel asks the API how far the person is. */
  isCampaign?: boolean;
};

/** Invites one person to the interview with AI by voice. The team hands over the link, because no email is sent. */
export function InvitationPanel({ applicationId, isCampaign }: InvitationPanelProps) {
  const id = useId();
  const invitation = useInvitation(applicationId);
  const invite = useInvite(applicationId);
  const { can } = usePermissions();
  const [isInviting, setIsInviting] = useState(false);
  const canInvite = can('candidates.update');
  const { data: hiring, isError: isHiringUnknown } = useHiringState(applicationId, canInvite && !isCampaign);
  // The API refuses a link without an interview round. When the check itself fails, let the API decide.
  const canCreate =
    isCampaign ||
    (hiring ? !!hiring.campaignId && !hiring.isClosed && (hiring.isInInterview || !!invitation.data) : isHiringUnknown);

  const close = () => {
    setIsInviting(false);
    // The pop-up opens with the form again.
    invite.reset();
  };

  return (
    <Panel aria-labelledby={id}>
      <h2 id={id}>Voice interview</h2>
      <AsyncContent
        data={invitation.data}
        error={invitation.error}
        onRetry={() => void invitation.refetch()}
        loadingLabel="Loading the invitation…"
      >
        {(current) => (
          <>
            {current ? (
              <InvitationDetails invitation={current} />
            ) : (
              <p>
                AI interviewers talk with the candidate and ask about the skills of the job. You decide what happens
                next.
              </p>
            )}
            {canInvite && current && USABLE_STATES.includes(current.state) && (
              <InvitationLinkSection applicationId={applicationId} invitationId={current.id} />
            )}
            {canInvite && current?.state === 'running' && (
              <p className="text-muted-foreground">The invitation cannot change while the interview is going on.</p>
            )}
            {canInvite && !current && hiring && !hiring.isClosed && (
              <InviteNextStep applicationId={applicationId} hiring={hiring} />
            )}
            {canInvite && current?.state !== 'running' && (
              <div className="flex flex-wrap gap-3 empty:hidden">
                {canCreate && (
                  <Button
                    type="button"
                    variant={current || hiring ? 'outline' : 'default'}
                    onClick={() => setIsInviting(true)}
                  >
                    <SendIcon aria-hidden />
                    {current ? 'Create a new link' : 'Create an interview link'}
                  </Button>
                )}
                {(current?.state === 'upcoming' || current?.state === 'open') && (
                  <WithdrawButton applicationId={applicationId} />
                )}
              </div>
            )}
          </>
        )}
      </AsyncContent>

      <Modal
        open={isInviting}
        onOpenChange={(isOpen) => !isOpen && close()}
        size="lg"
        title={invite.data ? 'The interview link is ready' : 'Create an interview link'}
        description={
          invite.data
            ? 'Send it to the candidate. You also find it on this page later.'
            : invitation.data
              ? 'The link and the code from before stop working.'
              : undefined
        }
      >
        {invite.data ? (
          <InviteCreatedView created={invite.data} onDone={close} />
        ) : (
          <InviteForm onSubmit={invite.mutateAsync} />
        )}
      </Modal>
    </Panel>
  );
}

function InvitationDetails({ invitation }: { invitation: Invitation }) {
  const { starts_at, ends_at, time_zone, minutes, recording_mode, proctoring, questions, consented_at } = invitation;
  const badge = invitationBadge(invitation);
  return (
    <>
      <Badge variant={badge.variant}>{badge.label}</Badge>
      <KeyValueList
        items={[
          { label: 'Opens', value: formatDateTime(starts_at, time_zone) },
          { label: 'Closes', value: formatDateTime(ends_at, time_zone) },
          { label: 'Length', value: plural(minutes, 'minute') },
          { label: 'Recording', value: RECORDING_MODES[recording_mode] },
          { label: 'Camera checks', value: proctoring?.is_enabled ? 'On' : 'Off' },
          ...(questions.length ? [{ label: 'Your own questions', value: questions.length }] : []),
          { label: 'Notice', value: consented_at ? `Accepted ${formatDateTime(consented_at)}` : 'Not accepted yet' },
        ]}
      />
    </>
  );
}

function WithdrawButton({ applicationId }: { applicationId: string }) {
  const revoke = useRevokeInvitation(applicationId);
  const [isAsking, setIsAsking] = useState(false);
  return (
    <>
      <Button type="button" variant="outline-destructive" onClick={() => setIsAsking(true)}>
        Withdraw
      </Button>
      <ConfirmDialog
        open={isAsking}
        onOpenChange={setIsAsking}
        title="Withdraw the invitation?"
        description="The link and the code stop working. You can create a new link later."
        confirmLabel="Withdraw"
        isConfirming={revoke.isPending}
        onConfirm={() =>
          revoke.mutate(undefined, {
            onSuccess: () => notify.success('The invitation is withdrawn.'),
            onError: ({ message }) => notify.danger(message),
            onSettled: () => setIsAsking(false),
          })
        }
      />
    </>
  );
}
