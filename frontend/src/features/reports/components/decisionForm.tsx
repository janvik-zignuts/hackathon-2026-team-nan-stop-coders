'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useState } from 'react';
import { FormProvider, useForm, useWatch } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { TextAreaField } from '@/components/form/textAreaField';
import { OptionCard } from '@/components/optionCard';
import { Button } from '@/components/ui/button';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { decisionLabels } from '../decisionLabels';
import { decisionFields, decisionSchema, type DecisionInput } from '../schema';
import { DECISIONS, type Report } from '../types';

type DecisionFormProps = {
  /** Used in the confirmation. */
  firstName: string;
  decision: Report['decision'];
  onSubmit: (input: DecisionInput) => Promise<unknown>;
};

export function DecisionForm({ firstName, decision, onSubmit }: DecisionFormProps) {
  const form = useForm<DecisionInput>({
    resolver: zodResolver(decisionSchema),
    defaultValues: { decision: decision?.value, note: decision?.note ?? '' },
  });
  const [message, setMessage] = useState('');
  const picked = useWatch({ control: form.control, name: 'decision' });
  const { isSubmitting } = form.formState;

  const save = async (values: DecisionInput) => {
    setMessage('');
    try {
      await onSubmit(values);
      setMessage(`Saved: ${decisionLabels[values.decision]}. ${firstName} is not told until you contact them.`);
    } catch (error) {
      applyServerErrors(error, decisionFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(save)}>
        <FormFields>
          <div className="flex flex-col gap-4">
            <fieldset className="flex flex-col gap-2">
              <legend className="sr-only">Decision</legend>
              {DECISIONS.map((value) => (
                <OptionCard
                  key={value}
                  type="radio"
                  value={value}
                  {...form.register('decision', { onChange: () => setMessage('') })}
                >
                  {decisionLabels[value]}
                </OptionCard>
              ))}
            </fieldset>
            <TextAreaField<DecisionInput>
              name="note"
              label="Note for your team"
              rows={3}
              placeholder="Why you decided this"
            />
            <FormError />
            <Button type="submit" disabled={!picked || isSubmitting} aria-busy={isSubmitting}>
              {isSubmitting ? 'Saving…' : 'Save decision'}
            </Button>
          </div>
        </FormFields>
        <p role="status" className="mt-4 empty:mt-0">
          {message}
        </p>
      </form>
    </FormProvider>
  );
}
