'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useState } from 'react';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { formatDay } from '@/lib/formatDate';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { notify } from '@/lib/notify';

import { useAskForHelp } from '../api/hooks/useAskForHelp';
import { helpLabels } from '../display';
import { helpSchema, type HelpInput } from '../schema';
import { HELP_TYPES, type CandidatePage } from '../types';

const OPTIONS = HELP_TYPES.map((value) => ({ value, label: helpLabels[value] }));

/** Asking for more time, fewer checks or a person. The company answers by email. */
export function HelpPanel({ page }: { page: CandidatePage }) {
  const [isAsking, setIsAsking] = useState(false);
  const waiting = page.help_request;

  return (
    <Panel aria-labelledby="help-title">
      <h2 id="help-title">Need a change?</h2>
      {waiting ? (
        <div role="status" className="flex flex-col gap-1">
          <p>
            You wrote on {formatDay(waiting.created_at)}: <strong>{helpLabels[waiting.type]}</strong>.
          </p>
          {waiting.note && <p className="wrap-break-word whitespace-pre-line text-muted-foreground">{waiting.note}</p>}
          <p>{page.organisation_name} answers by email. Wait for the answer before you start a step.</p>
        </div>
      ) : (
        <p>Ask before you start a step. Asking does not change your score.</p>
      )}
      {isAsking ? (
        <HelpForm onDone={() => setIsAsking(false)} />
      ) : (
        <Button type="button" variant="outline" className="self-start max-sm:w-full" onClick={() => setIsAsking(true)}>
          {waiting ? 'Ask for something else' : 'Ask for help'}
        </Button>
      )}
    </Panel>
  );
}

function HelpForm({ onDone }: { onDone: () => void }) {
  const form = useForm<HelpInput>({
    resolver: zodResolver(helpSchema),
    mode: 'all',
    defaultValues: { type: '', note: '' },
  });
  const ask = useAskForHelp();

  const submit = async ({ type, note }: HelpInput) => {
    if (!type) return;
    try {
      await ask.mutateAsync({ type, note });
      notify.success('Sent. You will get an email with the answer.');
      onDone();
    } catch (error) {
      applyServerErrors(error, ['type', 'note'], form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <div className="flex flex-col gap-4">
            <SelectField<HelpInput> name="type" label="What do you need?" options={OPTIONS} required />
            <TextAreaField<HelpInput>
              name="note"
              label="Tell us more"
              isOptional
              description="Only the hiring team reads this."
              rows={3}
            />
            <FormError />
            <div className="flex flex-wrap gap-3">
              <SubmitButton pendingLabel="Sending…" className="max-sm:w-full">
                Send request
              </SubmitButton>
              <Button type="button" variant="outline" className="max-sm:w-full" onClick={onDone}>
                Cancel
              </Button>
            </div>
          </div>
        </FormFields>
      </form>
    </FormProvider>
  );
}
