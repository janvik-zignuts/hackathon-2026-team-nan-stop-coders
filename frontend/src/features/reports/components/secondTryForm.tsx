'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useForm, useWatch } from 'react-hook-form';
import * as z from 'zod';

import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { notify } from '@/lib/notify';

import { useOfferSecondTry } from '../api/hooks/useOfferSecondTry';
import { findWindowProblem, secondTryWindowSchema, toWindowInput, type WindowFields as WindowValues } from '../schema';
import type { Report, StepResult } from '../types';
import { toDefaultWindow } from '../windowDefaults';
import { DialogForm } from './dialogForm';
import { MessageEditor } from './messageEditor';
import { WindowFields } from './windowFields';

const anyWindow = z.object({ starts_at: z.string(), ends_at: z.string() });

/** Lets a candidate take a step again. The interview needs a new time. */
export function SecondTryForm({ report, step, onDone }: { report: Report; step: StepResult; onDone: () => void }) {
  const offerSecondTry = useOfferSecondTry(report.id);
  const isInterview = step.kind === 'interview';
  const form = useForm<WindowValues>({
    resolver: zodResolver(isInterview ? secondTryWindowSchema : anyWindow),
    mode: 'all',
    defaultValues: toDefaultWindow(report.window),
  });
  const [starts_at, ends_at] = useWatch({ control: form.control, name: ['starts_at', 'ends_at'] });
  const window = { starts_at, ends_at };
  const isReady = !isInterview || !findWindowProblem(window);

  const save = async (values: WindowValues) => {
    try {
      await offerSecondTry.mutateAsync({
        step_id: step.step_id,
        ...(isInterview && { window: toWindowInput(values) }),
      });
      notify.success('Second try offered. The email is on its way.');
      onDone();
    } catch (error) {
      applyServerErrors(error, ['starts_at', 'ends_at'], form.setError);
    }
  };

  return (
    <DialogForm form={form} onSubmit={save} submitLabel="Offer and send the email" pendingLabel="Sending…">
      <p>
        The latest finished try counts for the score. You can still read the earlier one. A session that stopped ends
        now.
      </p>
      {isInterview && <WindowFields />}
      <MessageEditor
        applicationId={report.id}
        preview={isReady ? { template: 'second_try', ...(isInterview && toWindowInput(window)) } : null}
        message={null}
      />
    </DialogForm>
  );
}
