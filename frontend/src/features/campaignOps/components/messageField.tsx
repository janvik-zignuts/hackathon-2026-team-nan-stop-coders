'use client';

import { MailIcon } from 'lucide-react';
import { useState } from 'react';
import { useFormContext, type FieldValues, type Path, type PathValue } from 'react-hook-form';

import { TextAreaField } from '@/components/form/textAreaField';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { usePreviewMessage } from '../api/hooks/usePreviewMessage';
import { errorText, toTimeWindow } from '../display';
import type { MessageTemplate } from '../types';

type MessageFieldProps = { applicationId: string; template: MessageTemplate; hasWindow?: boolean };

/** Shows the email before it goes out, and lets the person change it. The form needs a text field `message`. */
export function MessageField<T extends FieldValues & { message: string }>({
  applicationId,
  template,
  hasWindow = false,
}: MessageFieldProps) {
  const name = 'message' as Path<T>;
  const form = useFormContext<T>();
  const preview = usePreviewMessage(applicationId);
  const [subject, setSubject] = useState<string | null>(null);

  const write = (text: string) =>
    form.setValue(name, text as PathValue<T, Path<T>>, { shouldValidate: true, shouldDirty: true });

  const show = () => {
    const { startsAt, endsAt } = form.getValues();
    const times = hasWindow && startsAt && endsAt ? toTimeWindow({ startsAt, endsAt }) : {};
    preview.mutate(
      { template, ...times },
      {
        onSuccess: (message) => {
          setSubject(message.subject);
          write(message.body);
        },
        onError: (error) => notify.danger(errorText(error)),
      },
    );
  };

  if (subject === null) {
    return (
      <div className="flex flex-col items-start gap-2">
        <p className="text-muted-foreground">The candidate gets our standard email.</p>
        <Button type="button" variant="ghost" disabled={preview.isPending} onClick={show}>
          <MailIcon aria-hidden />
          {preview.isPending ? 'Loading the email…' : 'Read and change the email'}
        </Button>
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-2">
      <TextAreaField<T>
        name={name}
        label={`Email: ${subject}`}
        rows={8}
        description={
          hasWindow
            ? 'Keep [personal link]. If you change the times above, load the standard text again.'
            : 'Keep [personal link] where the email has it.'
        }
      />
      <div className="flex flex-wrap gap-2">
        {hasWindow && (
          <Button type="button" variant="ghost" disabled={preview.isPending} onClick={show}>
            Load the standard text again
          </Button>
        )}
        <Button
          type="button"
          variant="ghost"
          onClick={() => {
            write('');
            setSubject(null);
          }}
        >
          Send the standard email
        </Button>
      </div>
    </div>
  );
}
