'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { MailIcon } from 'lucide-react';
import { useState } from 'react';
import { FormProvider, useForm, useFormContext, useWatch } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { OptionCard } from '@/components/optionCard';
import { Button } from '@/components/ui/button';
import { ApiError } from '@/lib/api/errors';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { notify } from '@/lib/notify';
import { isCall } from '@/lib/roundKind';

import { useDecide } from '../api/hooks/useDecide';
import { usePreviewEmail } from '../api/hooks/usePreviewEmail';
import { emailFor, outcomeLabels } from '../display';
import { createDecisionSchema, type DecisionInput } from '../schema';
import type { DecisionEmail, Outcome, Report, TimeWindow } from '../types';

function getOptions({ on_hold: isOnHold, allowed }: Report): { value: Outcome; description: string }[] {
  const next = allowed.next_step;
  return [
    ...(next
      ? [{ value: 'move_forward' as const, description: `Open the next round${next.name ? `: ${next.name}` : ''}.` }]
      : []),
    { value: 'select', description: 'Offer the role.' },
    isOnHold
      ? { value: 'end_hold', description: 'Continue with them. No email goes out.' }
      : { value: 'hold', description: 'Decide later. No email goes out.' },
    { value: 'reject', description: 'Close the application kindly.' },
  ];
}

const toTimeWindow = ({ starts_at: start, ends_at: end }: DecisionInput['window']): TimeWindow | undefined =>
  start && end
    ? {
        starts_at: new Date(start).toISOString(),
        ends_at: new Date(end).toISOString(),
        time_zone: Intl.DateTimeFormat().resolvedOptions().timeZone,
      }
    : undefined;

export function DecisionForm({ report, onDone }: { report: Report; onDone: () => void }) {
  const nextStep = report.allowed.next_step;
  const opensCall = isCall(nextStep?.kind);
  const form = useForm<DecisionInput>({
    resolver: zodResolver(createDecisionSchema(opensCall)),
    mode: 'all',
    defaultValues: { reason: '', window: { starts_at: '', ends_at: '' } },
  });
  // Without a default nothing is chosen at first, which the type does not say.
  const outcome: Outcome | undefined = useWatch({ control: form.control, name: 'outcome' });
  const decide = useDecide(report.id);
  /** The API asks for a second yes while checks are open or the score is not complete. */
  const [warning, setWarning] = useState('');
  const email = emailFor(outcome, nextStep);
  const needsWindow = outcome === 'move_forward' && opensCall;

  const submit = async (values: DecisionInput) => {
    try {
      const { message_queued: isEmailSent } = await decide.mutateAsync({
        outcome: values.outcome,
        version: report.version,
        reason: values.reason,
        ...(warning && { confirm: true }),
        ...(needsWindow && { window: toTimeWindow(values.window) }),
      });
      notify.success(
        isEmailSent ? 'Decision saved. The email is on its way.' : 'Decision saved. The candidate was not told.',
      );
      onDone();
    } catch (error) {
      if (error instanceof ApiError && error.data.needs_confirmation) {
        setWarning(error.message);
        return;
      }
      // Someone else was first. The report is loaded again, and must be read before deciding once more.
      if (error instanceof ApiError && error.status === 409 && 'version' in error.data) {
        notify.danger(error.message);
        onDone();
        return;
      }
      applyServerErrors(error, ['outcome', 'reason', 'window.starts_at', 'window.ends_at'], form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <div className="flex flex-col gap-5">
            <fieldset className="grid grid-cols-[repeat(auto-fit,minmax(min(13rem,100%),1fr))] gap-3">
              <legend className="sr-only">Decision</legend>
              {getOptions(report).map(({ value, description }) => (
                <OptionCard
                  key={value}
                  type="radio"
                  value={value}
                  description={description}
                  className="items-start bg-background"
                  {...form.register('outcome', { onChange: () => setWarning('') })}
                >
                  {outcomeLabels[value]}
                </OptionCard>
              ))}
            </fieldset>
            <TextAreaField<DecisionInput>
              name="reason"
              label="Your reason"
              rows={3}
              required={outcome !== 'end_hold'}
              className="bg-background"
              description="Only your team sees this. It is not in the email."
            />
            {needsWindow && (
              <fieldset className="grid gap-4 panel:grid-cols-2">
                <legend className="mb-2">When can they join the call? Times are in your time zone.</legend>
                <TextField<DecisionInput> name="window.starts_at" type="datetime-local" label="Opens" required />
                <TextField<DecisionInput> name="window.ends_at" type="datetime-local" label="Closes" required />
              </fieldset>
            )}
            {email && <EmailPreview key={email} applicationId={report.id} template={email} />}
            <FormError />
            {warning && (
              <p role="alert" className="rounded-lg bg-warning p-3 text-warning-foreground">
                {warning}
              </p>
            )}
            <div className="flex flex-wrap gap-3">
              <SubmitButton pendingLabel="Saving…" disabled={!outcome}>
                {warning ? 'Decide anyway' : email ? 'Save and send the email' : 'Save decision'}
              </SubmitButton>
              <Button type="button" variant="outline" className="bg-background" onClick={onDone}>
                Cancel
              </Button>
            </div>
          </div>
        </FormFields>
      </form>
    </FormProvider>
  );
}

/** The email goes out with the decision, so people can read it before they save. */
function EmailPreview({ applicationId, template }: { applicationId: string; template: DecisionEmail }) {
  const { getValues } = useFormContext<DecisionInput>();
  const preview = usePreviewEmail(applicationId);
  const show = () =>
    preview.mutate(
      {
        template,
        window:
          template === 'interview_invite' || template === 'discussion_next'
            ? toTimeWindow(getValues('window'))
            : undefined,
      },
      { onError: (error) => notify.danger(error.message) },
    );

  return (
    <div className="flex flex-col items-start gap-3">
      <p>The candidate gets an email about this decision.</p>
      {preview.data && (
        <div className="flex w-full flex-col gap-1.5 rounded-lg bg-background px-5 py-4 wrap-break-word">
          <span className="text-sm text-muted-foreground">The email they get</span>
          <strong>{preview.data.subject}</strong>
          <p className="whitespace-pre-wrap">{preview.data.body}</p>
        </div>
      )}
      <Button type="button" variant="ghost" disabled={preview.isPending} onClick={show}>
        <MailIcon aria-hidden />
        {preview.isPending ? 'Loading the email…' : preview.data ? 'Load it again' : 'Read the email'}
      </Button>
    </div>
  );
}
