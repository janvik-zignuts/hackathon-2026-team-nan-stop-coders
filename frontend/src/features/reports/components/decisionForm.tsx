'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useState } from 'react';
import { useForm, useWatch } from 'react-hook-form';

import { TextAreaField } from '@/components/form/textAreaField';
import { Note } from '@/components/note';
import { OptionCard } from '@/components/optionCard';
import { FieldError } from '@/components/ui/field';
import { ApiError } from '@/lib/api/errors';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { notify } from '@/lib/notify';

import { useDecide } from '../api/hooks/useDecide';
import { countOf, getFirstName, STEP_NAMES } from '../labels';
import { getOutcomes } from '../rules';
import { createDecisionSchema, findWindowProblem, toWindowInput, type DecisionInput } from '../schema';
import type { MessageTemplate, Outcome, PreviewBody, Report } from '../types';
import { toDefaultWindow } from '../windowDefaults';
import { DialogForm } from './dialogForm';
import { MessageEditor } from './messageEditor';
import { WindowFields } from './windowFields';

const LABELS: Record<Outcome, string> = {
  move_forward: 'Move forward',
  select: 'Shortlist',
  hold: 'Put on hold',
  end_hold: 'End the hold',
  reject: 'Reject',
};

const DONE: Record<Outcome, string> = {
  move_forward: 'Moved forward.',
  select: 'Shortlisted.',
  hold: 'Put on hold.',
  end_hold: 'The hold has ended.',
  reject: 'Rejected.',
};

const describe = (outcome: Outcome, nextStep: string) =>
  ({
    move_forward: `Opens the ${nextStep}.`,
    select: 'You want to hire them. This is final.',
    hold: 'Decide later. No email goes out.',
    end_hold: 'They continue where they were. No email goes out.',
    reject: 'Closes the application kindly. This is final.',
  })[outcome];

type DecisionFormProps = { report: Report; initialOutcome?: Outcome; onDone: () => void };

export function DecisionForm({ report, initialOutcome, onDone }: DecisionFormProps) {
  const decide = useDecide(report.id);
  // From when the form was opened. The page may load again meanwhile, and that must not hide someone else's decision.
  const [version] = useState(report.version);
  const outcomes = getOutcomes(report);
  const nextKind = report.allowed.next_step?.kind;
  const nextStep = nextKind ? STEP_NAMES[nextKind].toLowerCase() : 'next step';
  const needsWindow = nextKind === 'interview';

  const form = useForm<DecisionInput>({
    resolver: zodResolver(createDecisionSchema(needsWindow)),
    mode: 'all',
    defaultValues: { outcome: initialOutcome, reason: '', ...toDefaultWindow(report.window) },
  });
  const [outcome, starts_at, ends_at] = useWatch({
    control: form.control,
    name: ['outcome', 'starts_at', 'ends_at'],
  });
  const [message, setMessage] = useState<string | null>(null);
  /** What the API wants confirmed, and for which decision. */
  const [toConfirm, setToConfirm] = useState<{ outcome: Outcome; text: string } | null>(null);
  const isConfirming = !!toConfirm && toConfirm.outcome === outcome;

  const asksWindow = needsWindow && outcome === 'move_forward';
  const template = getTemplate(outcome, needsWindow);
  const window = { starts_at, ends_at };
  const isWindowReady = !asksWindow || !findWindowProblem(window);
  const preview: PreviewBody | null =
    template && isWindowReady ? { template, ...(asksWindow && toWindowInput(window)) } : null;

  const save = async (values: DecisionInput) => {
    try {
      const result = await decide.mutateAsync({
        outcome: values.outcome,
        reason: values.reason,
        version,
        ...(isConfirming && { confirm: true }),
        ...(asksWindow && { window: toWindowInput(values) }),
        ...(template && message?.trim() && { message }),
      });
      notify.success(`${DONE[values.outcome]}${result.message_queued ? ' The email is on its way.' : ''}`);
      onDone();
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        if (error.data.needs_confirmation) {
          setToConfirm({ outcome: values.outcome, text: describeOpenWork(error.data) });
          return;
        }
        if (error.data.version !== undefined) {
          notify.warning('Someone else changed this candidate first. The page now shows the latest. Please check it.');
          onDone();
          return;
        }
      }
      applyServerErrors(error, ['outcome', 'reason', 'starts_at', 'ends_at'], form.setError);
    }
  };

  const action = outcome ? LABELS[outcome] : 'Save decision';
  return (
    <DialogForm
      form={form}
      onSubmit={save}
      submitLabel={isConfirming ? `${action} anyway` : template ? `${action} and send the email` : action}
      submitVariant={outcome === 'reject' ? 'destructive' : 'default'}
      pendingLabel="Saving…"
    >
      <fieldset className="grid gap-3 sm:grid-cols-2">
        <legend className="mb-2 font-bold">Decision</legend>
        {outcomes.map((value) => (
          <OptionCard
            key={value}
            type="radio"
            value={value}
            description={describe(value, nextStep)}
            {...form.register('outcome', { onChange: () => setMessage(null) })}
          >
            {LABELS[value]}
          </OptionCard>
        ))}
        <FieldError className="sm:col-span-2" errors={[form.formState.errors.outcome]} />
      </fieldset>
      {asksWindow && <WindowFields />}
      <TextAreaField<DecisionInput>
        name="reason"
        label="Your reason"
        isOptional={outcome === 'end_hold'}
        description={`Only your team sees it. ${getFirstName(report.name)} never does.`}
        maxLength={2000}
      />
      {template && (
        <MessageEditor
          key={template}
          applicationId={report.id}
          preview={preview}
          message={message}
          onMessageChange={setMessage}
        />
      )}
      {isConfirming && (
        <div role="alert">
          <Note>{toConfirm.text}</Note>
        </div>
      )}
    </DialogForm>
  );
}

/** The email of a decision. A hold sends none. */
function getTemplate(outcome: Outcome | undefined, opensInterview: boolean): MessageTemplate | null {
  if (outcome === 'move_forward') return opensInterview ? 'interview_invite' : 'test_open';
  if (outcome === 'select') return 'selected';
  return outcome === 'reject' ? 'not_selected' : null;
}

function describeOpenWork({ unchecked_warnings, score_status }: Record<string, unknown>): string {
  const count = typeof unchecked_warnings === 'number' ? unchecked_warnings : 0;
  const parts = [
    count > 0 && `${countOf(count, 'warning')} ${count === 1 ? 'is' : 'are'} not checked.`,
    score_status === 'incomplete' && 'The score is not complete.',
    score_status === 'not_started' && 'There is no score yet.',
  ].filter(Boolean);
  return `${parts.join(' ')} You can still decide now. Press the button again if you are sure.`;
}
