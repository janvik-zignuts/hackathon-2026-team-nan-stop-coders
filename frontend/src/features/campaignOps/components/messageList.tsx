'use client';

import { SendIcon } from 'lucide-react';

import { AsyncContent } from '@/components/asyncContent';
import { PageControls } from '@/components/pageControls';
import { TextLink } from '@/components/textLink';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatDateTime } from '@/lib/formatDate';
import { useLocalPagination } from '@/lib/hooks/useLocalPagination';
import { labelOf } from '@/lib/labelOf';
import { notify } from '@/lib/notify';
import { Can } from '@/lib/rbac/can';

import { useMessages } from '../api/hooks/useMessages';
import { useResendMessage } from '../api/hooks/useResendMessage';
import { errorText, messageLabels, messageStatusDisplay } from '../display';
import type { Message } from '../types';

/** The emails to one person. The page "Messages" shows those to everyone. */
export function MessageList({ applicationId }: { applicationId: string }) {
  const { page, pageSize, setPage, setPageSize } = useLocalPagination();
  const messages = useMessages({ application_id: applicationId, page, page_size: pageSize });
  return (
    <AsyncContent
      data={messages.data}
      error={messages.error}
      onRetry={() => void messages.refetch()}
      loadingLabel="Loading the emails…"
    >
      {({ items, total }) =>
        items.length ? (
          <>
            <MessageItems items={items} />
            <PageControls
              page={page}
              pageSize={pageSize}
              total={total}
              onPageChange={setPage}
              onPageSizeChange={setPageSize}
            />
          </>
        ) : (
          <p className="text-muted-foreground">No emails yet.</p>
        )
      }
    </AsyncContent>
  );
}

export function MessageItems({ items, showPerson = false }: { items: Message[]; showPerson?: boolean }) {
  return (
    <ul className="flex flex-col gap-3">
      {items.map((message) => (
        <MessageRow key={message.id} message={message} showPerson={showPerson} />
      ))}
    </ul>
  );
}

function MessageRow({ message, showPerson }: { message: Message; showPerson: boolean }) {
  const resend = useResendMessage();
  const status = messageStatusDisplay[message.status];
  // The server takes a message that failed, or that was only written down because email is off.
  const canResend = (message.status === 'failed' || message.status === 'simulated') && !!message.to_email;

  return (
    <li className="flex min-w-0 flex-col gap-2 rounded-lg border bg-card p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <strong className="wrap-break-word">{message.subject || labelOf(messageLabels, message.template)}</strong>
        <Badge variant={status.variant}>{status.label}</Badge>
      </div>
      {showPerson && (
        <TextLink
          className="self-start py-0"
          href={`/campaigns/${message.campaign_id}/candidates/${message.application_id}`}
        >
          {message.candidate_name}
        </TextLink>
      )}
      <p className="text-sm wrap-break-word text-muted-foreground">
        {[
          labelOf(messageLabels, message.template),
          message.to_email,
          formatDateTime(message.sent_at ?? message.created_at),
        ]
          .filter(Boolean)
          .join(', ')}
      </p>
      <details>
        <summary className="cursor-pointer py-2 font-bold text-primary">Read the email</summary>
        <p className="wrap-break-word whitespace-pre-wrap">{message.body}</p>
      </details>
      {canResend && (
        <Can permissions={['candidates.update']}>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="self-start"
            disabled={resend.isPending}
            onClick={() =>
              resend.mutate(message.id, {
                onSuccess: () => notify.success('The email will be sent again.'),
                onError: (error) => notify.danger(errorText(error)),
              })
            }
          >
            <SendIcon aria-hidden />
            Send again
          </Button>
        </Can>
      )}
    </li>
  );
}
