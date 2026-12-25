'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useState } from 'react';
import { useForm, useWatch } from 'react-hook-form';

import { OptionCard } from '@/components/optionCard';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { notify } from '@/lib/notify';

import { useOfferTime } from '../api/hooks/useOfferTime';
import { findWindowProblem, toWindowInput, windowSchema, type WindowFormInput } from '../schema';
import type { Report } from '../types';
import { toDefaultWindow } from '../windowDefaults';
import { DialogForm } from './dialogForm';
import { MessageEditor } from './messageEditor';
import { WindowFields } from './windowFields';

/** Sets or changes when the candidate can join the interview. */
export function OfferTimeForm({ report, onDone }: { report: Report; onDone: () => void }) {
  const offerTime = useOfferTime(report.id);
  const form = useForm<WindowFormInput>({
    resolver: zodResolver(windowSchema),
    mode: 'all',
    defaultValues: { ...toDefaultWindow(report.window), notify: true },
  });
  const [starts_at, ends_at, sendsEmail] = useWatch({
    control: form.control,
    name: ['starts_at', 'ends_at', 'notify'],
  });
  const [message, setMessage] = useState<string | null>(null);
  const window = { starts_at, ends_at };
  const template = report.window ? 'new_time' : 'interview_invite';

  const save = async (values: WindowFormInput) => {
    try {
      const { message_queued } = await offerTime.mutateAsync({
        ...toWindowInput(values),
        notify: values.notify,
        ...(values.notify && message?.trim() && { message }),
      });
      notify.success(message_queued ? 'Time saved. The email is on its way.' : 'Time saved. No email was sent.');
      onDone();
    } catch (error) {
      applyServerErrors(error, ['starts_at', 'ends_at'], form.setError);
    }
  };

  return (
    <DialogForm
      form={form}
      onSubmit={save}
      submitLabel={sendsEmail ? 'Save and send the email' : 'Save the time'}
      pendingLabel="Saving…"
    >
      <WindowFields />
      <OptionCard {...form.register('notify')}>Tell them by email</OptionCard>
      {sendsEmail && (
        <MessageEditor
          applicationId={report.id}
          preview={findWindowProblem(window) ? null : { template, ...toWindowInput(window) }}
          message={message}
          onMessageChange={setMessage}
        />
      )}
    </DialogForm>
  );
}
