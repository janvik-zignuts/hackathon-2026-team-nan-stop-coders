'use client';

import { useState } from 'react';
import { toast } from 'sonner';

import { AsyncContent } from '@/components/asyncContent';

import { useInviteSetup } from '../api/hooks/useInviteSetup';
import { useSendInvite } from '../api/hooks/useSendInvite';
import { getFirstName } from '../display';
import type { Candidate } from '../types';
import { InvitePanel } from './invitePanel';

export function InviteSection({ candidate: { id, name } }: { candidate: Candidate }) {
  const setup = useInviteSetup(id);
  const sendInvite = useSendInvite();
  const [message, setMessage] = useState('');
  const firstName = getFirstName(name);

  const copyLink = async (link: string) => {
    try {
      await navigator.clipboard.writeText(link);
      setMessage(`Link copied. Paste it into your message to ${firstName}.`);
    } catch {
      setMessage('Could not copy. Select the link and copy it.');
    }
  };

  return (
    <AsyncContent
      data={setup.data}
      error={setup.error}
      onRetry={() => void setup.refetch()}
      loadingLabel="Loading the invite…"
    >
      {(data) => (
        <InvitePanel
          candidateId={id}
          setup={data}
          message={message}
          isSending={sendInvite.isPending}
          onCopy={(link) => void copyLink(link)}
          onSend={(choice) =>
            sendInvite.mutate(
              { id, ...choice },
              {
                onSuccess: () => setMessage(`Invite sent to ${firstName}.`),
                onError: (error) => toast.error(error.message),
              },
            )
          }
        />
      )}
    </AsyncContent>
  );
}
