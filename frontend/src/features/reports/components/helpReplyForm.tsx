'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useForm, useWatch } from 'react-hook-form';

import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { OptionCard } from '@/components/optionCard';
import { FieldError } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { notify } from '@/lib/notify';

import { useReplyToHelp } from '../api/hooks/useReplyToHelp';
import { helpReplySchema, type HelpReplyInput } from '../schema';
import type { HelpAction, HelpType, TeamRequest } from '../types';
import { DialogForm } from './dialogForm';

const APPROVE: Partial<Record<HelpType, string>> = {
  extra_time: 'They get half as much time again, from the next step they start.',
  text_only: 'They answer by typing, from the next step they start.',
  fewer_checks: 'The camera stays off, from the next step they start.',
};

type HelpReplyFormProps = { applicationId: string; request: TeamRequest & { id: string }; onDone: () => void };

export function HelpReplyForm({ applicationId, request, onDone }: HelpReplyFormProps) {
  const reply = useReplyToHelp(applicationId);
  const form = useForm<HelpReplyInput>({
    resolver: zodResolver(helpReplySchema),
    mode: 'all',
    defaultValues: { reply: '', meeting_url: '' },
  });
  const action = useWatch({ control: form.control, name: 'action' });

  const options: { value: HelpAction; label: string; description: string }[] = [
    // The API refuses to approve a talk with a person: it has to be arranged.
    ...(request.help_type === 'human_interview'
      ? []
      : [
          {
            value: 'approve' as const,
            label: 'Approve',
            description: (request.help_type && APPROVE[request.help_type]) ?? 'Tells them that you agree.',
          },
        ]),
    ...(request.help_status === 'waiting'
      ? [{ value: 'talk' as const, label: 'Reply only', description: 'You can still approve or arrange later.' }]
      : []),
    {
      value: 'arrange',
      label: 'Arrange a talk with a person',
      description: 'They get your meeting link. The AI interview is left out.',
    },
  ];

  const save = async (values: HelpReplyInput) => {
    try {
      await reply.mutateAsync({
        requestId: request.id,
        body: {
          action: values.action,
          ...(values.reply && { reply: values.reply }),
          ...(values.action === 'arrange' && { meeting_url: values.meeting_url }),
        },
      });
      notify.success('Reply saved. The email is on its way.');
      onDone();
    } catch (error) {
      applyServerErrors(error, ['action', 'reply', 'meeting_url'], form.setError);
    }
  };

  return (
    <DialogForm form={form} onSubmit={save} submitLabel="Send the reply" pendingLabel="Sending…">
      {request.note && <blockquote className="rounded-lg bg-muted p-4 wrap-anywhere">“{request.note}”</blockquote>}
      <fieldset className="flex flex-col gap-3">
        <legend className="mb-2 font-bold">What do you want to do?</legend>
        {options.map(({ value, label, description }) => (
          <OptionCard key={value} type="radio" value={value} description={description} {...form.register('action')}>
            {label}
          </OptionCard>
        ))}
        <FieldError errors={[form.formState.errors.action]} />
      </fieldset>
      {action === 'arrange' && (
        <TextField<HelpReplyInput>
          name="meeting_url"
          label="Meeting link"
          type="url"
          inputMode="url"
          autoComplete="off"
          placeholder="https://"
          maxLength={500}
          required
        />
      )}
      <TextAreaField<HelpReplyInput>
        name="reply"
        label="Your reply"
        isOptional={action !== 'talk'}
        description={
          action === 'talk' ? 'They get it by email.' : 'They get it by email. Leave it empty to send a standard text.'
        }
        maxLength={2000}
      />
    </DialogForm>
  );
}
