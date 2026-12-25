'use client';

import { CircleAlertIcon, CircleCheckIcon } from 'lucide-react';

import { InviteLinkView } from '@/components/inviteLinkView';
import { Modal, ModalFooter } from '@/components/modal';
import { Button } from '@/components/ui/button';
import { copyLink } from '@/lib/copyLink';
import { formatDay } from '@/lib/formatDate';

import type { InviteLink } from '../types';

const CLOSE_AFTER_MS = 5000;

export type InviteResult = { invite: InviteLink; recipient: string };

/** Says that an invite was emailed, or hands over its link when the email could not be sent. */
export function InviteResultModal({ result, onClose }: { result: InviteResult | null; onClose: () => void }) {
  const isSent = !!result?.invite.email_sent;

  return (
    <Modal
      open={!!result}
      onOpenChange={(open) => !open && onClose()}
      size="sm"
      isCentered
      title={isSent ? 'Invite sent successfully' : 'Email not sent'}
      description={isSent ? 'They can join with the link in their email.' : 'Copy the link and share it with them.'}
      icon={isSent ? <CircleCheckIcon /> : <CircleAlertIcon />}
      // A link that has to be copied stays until it is closed by hand.
      closeAfterMs={isSent ? CLOSE_AFTER_MS : undefined}
    >
      {result && (
        <div className="flex flex-col gap-4">
          <dl className="space-y-3 rounded-xl bg-muted p-4 text-center">
            <div>
              <dt className="text-sm text-muted-foreground">{isSent ? 'Sent to' : 'Invite for'}</dt>
              <dd className="font-extrabold wrap-anywhere">{result.recipient}</dd>
            </div>
            <div>
              <dt className="text-sm text-muted-foreground">Link expires on</dt>
              <dd className="font-bold">{formatDay(result.invite.expires_at)}</dd>
            </div>
          </dl>
          {isSent ? (
            <ModalFooter>
              <Button type="button" className="w-full" onClick={onClose}>
                Done
              </Button>
            </ModalFooter>
          ) : (
            <InviteLinkView
              link={result.invite.invite_link}
              onCopy={() => void copyLink(result.invite.invite_link)}
              onDone={onClose}
            />
          )}
        </div>
      )}
    </Modal>
  );
}
