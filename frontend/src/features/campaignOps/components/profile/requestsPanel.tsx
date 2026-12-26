'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useState } from 'react';
import { FormProvider, useForm, useWatch } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatDateTime } from '@/lib/formatDate';
import { notify } from '@/lib/notify';

import { useReplyToHelp } from '../../api/hooks/useReplyToHelp';
import { helpLabels } from '../../display';
import { applyApiErrors } from '../../formErrors';
import { helpReplySchema, type HelpReplyInput } from '../../schema';
import type { ApplicationDetail, HelpType, TeamRequest } from '../../types';
import { CompleteDeletion } from '../completeDeletion';

const TITLES: Record<TeamRequest['kind'], string> = {
  help_request: 'Asked for help',
  session_stopped: 'The interview was stopped',
  new_time_requested: 'Asked for another interview time',
  missed_time: 'Missed the interview time',
  deletion_request: 'Asked to delete their data',
};

/** What the candidate asked for or what went wrong. The open ones come first. */
export function RequestsPanel({ application }: { application: ApplicationDetail }) {
  if (!application.requests.length) return null;
  const hasOpen = application.requests.some((request) => request.is_open);
  return (
    <Panel tone={hasOpen ? 'sun' : 'default'} aria-labelledby="requests-title">
      <h2 id="requests-title">Requests</h2>
      <ul className="flex flex-col gap-3">
        {application.requests.map((request) => (
          <Request
            key={`${request.kind}-${request.id ?? request.created_at}`}
            application={application}
            request={request}
          />
        ))}
      </ul>
    </Panel>
  );
}

function Request({ application, request }: { application: ApplicationDetail; request: TeamRequest }) {
  const [isAnswering, setIsAnswering] = useState(false);
  const { kind, id, is_open: isOpen, help_type: helpType } = request;
  const isHelp = kind === 'help_request' && !!id && !!helpType;
  // After "talk first", the request can still be approved or arranged.
  const canAnswer = isHelp && application.allowed.can_update && (isOpen || request.help_status === 'talking');

  return (
    <li className="flex min-w-0 flex-col gap-2 rounded-lg border bg-card p-4 text-foreground">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <strong>{helpType ? helpLabels[helpType] : TITLES[kind]}</strong>
        <Badge variant={isOpen ? 'warning' : 'secondary'}>{isOpen ? 'Waiting for you' : 'Answered'}</Badge>
      </div>
      <p className="text-muted-foreground">{formatDateTime(request.created_at)}</p>
      {request.note && <p className="wrap-break-word whitespace-pre-line">{request.note}</p>}
      {request.reply && <p className="wrap-break-word whitespace-pre-line">Your team wrote: {request.reply}</p>}
      {request.meeting_url && <p className="wrap-break-word">Meeting: {request.meeting_url}</p>}
      {isOpen && kind === 'session_stopped' && <p>Choose what happens in &quot;Steps and score&quot;.</p>}
      {isOpen && (kind === 'new_time_requested' || kind === 'missed_time') && (
        <p>Offer a new time in &quot;Interview time&quot;, or leave the step out.</p>
      )}
      {isOpen && kind === 'deletion_request' && id && (
        <CompleteDeletion
          requestId={id}
          name={application.name}
          canComplete={application.allowed.can_complete_deletion}
        />
      )}
      {canAnswer &&
        (isAnswering ? (
          <ReplyForm requestId={id} type={helpType} onDone={() => setIsAnswering(false)} />
        ) : (
          <Button type="button" size="sm" className="self-start" onClick={() => setIsAnswering(true)}>
            Answer
          </Button>
        ))}
    </li>
  );
}

/** What "approve" switches on. The other kinds have nothing to switch, so they need words or a meeting. */
const APPROVALS: Partial<Record<HelpType, string>> = {
  extra_time: 'Approve: 50% more time',
  text_only: 'Approve: answers by text only',
  fewer_checks: 'Approve: no camera checks',
};

function ReplyForm({ requestId, type, onDone }: { requestId: string; type: HelpType; onDone: () => void }) {
  const reply = useReplyToHelp();
  const approval = APPROVALS[type];
  const form = useForm<HelpReplyInput>({
    resolver: zodResolver(helpReplySchema),
    mode: 'all',
    defaultValues: {
      action: approval ? 'approve' : type === 'human_interview' || type === 'no_agreement' ? 'arrange' : 'talk',
      reply: '',
      meetingUrl: '',
    },
  });
  const action = useWatch({ control: form.control, name: 'action' });
  const options = [
    ...(approval ? [{ value: 'approve', label: approval }] : []),
    { value: 'talk', label: 'Write back first' },
    { value: 'arrange', label: 'Arrange an interview with a person' },
  ];

  const submit = async (values: HelpReplyInput) => {
    try {
      await reply.mutateAsync({
        id: requestId,
        action: values.action,
        ...(values.reply && { reply: values.reply }),
        ...(values.action === 'arrange' && { meeting_url: values.meetingUrl }),
      });
      notify.success('Answered. The candidate gets an email.');
      onDone();
    } catch (error) {
      applyApiErrors(error, { action: 'action', reply: 'reply', meeting_url: 'meetingUrl' }, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <div className="flex flex-col gap-3">
            <SelectField<HelpReplyInput> name="action" label="Your answer" options={options} required />
            {action === 'arrange' && (
              <>
                <p>The AI interview is left out for this person.</p>
                <TextField<HelpReplyInput>
                  name="meetingUrl"
                  type="url"
                  label="Meeting link"
                  placeholder="https://"
                  autoComplete="off"
                  required
                />
              </>
            )}
            <TextAreaField<HelpReplyInput>
              name="reply"
              label="Message to the candidate"
              description={action === 'talk' ? undefined : 'Leave it empty to send our standard text.'}
              rows={3}
              required={action === 'talk'}
            />
            <FormError />
            <div className="flex flex-wrap gap-3">
              <SubmitButton pendingLabel="Sending…">Send answer</SubmitButton>
              <Button type="button" variant="outline" onClick={onDone}>
                Cancel
              </Button>
            </div>
          </div>
        </FormFields>
      </form>
    </FormProvider>
  );
}
