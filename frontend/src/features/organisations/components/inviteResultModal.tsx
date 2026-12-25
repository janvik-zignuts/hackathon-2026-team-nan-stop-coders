import { CircleAlertIcon, CircleCheckIcon } from 'lucide-react';

import { InviteLinkView } from '@/components/inviteLinkView';
import { Modal } from '@/components/modal';
import { copyLink } from '@/lib/copyLink';

import { describeInvite } from '../inviteDescription';
import type { OwnerInviteLink } from '../types';

const CLOSE_AFTER_MS = 5000;

export type InviteResult = { invite: OwnerInviteLink; recipient: string };

/** Says that an invite was emailed, or hands over its link when the email could not be sent. */
export function InviteResultModal({ result, onClose }: { result: InviteResult | null; onClose: () => void }) {
  return (
    <Modal
      open={!!result}
      onOpenChange={(open) => !open && onClose()}
      title=""
      {...(result && describeInvite(result.invite, result.recipient))}
      icon={result?.invite.email_sent ? <CircleCheckIcon /> : <CircleAlertIcon />}
      // A link that has to be copied stays until it is closed by hand.
      closeAfterMs={result?.invite.email_sent ? CLOSE_AFTER_MS : undefined}
    >
      {result && !result.invite.email_sent && (
        <InviteLinkView
          link={result.invite.invite_link}
          onCopy={() => void copyLink(result.invite.invite_link)}
          onDone={onClose}
        />
      )}
    </Modal>
  );
}
