'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useState } from 'react';
import { FormProvider, useForm } from 'react-hook-form';

import { AsyncContent } from '@/components/asyncContent';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatDateTime } from '@/lib/formatDate';
import { labelOf } from '@/lib/labelOf';
import { notify } from '@/lib/notify';
import { plural } from '@/lib/plural';
import { stepLabels } from '@/lib/roundKind';

import { useReviewWarning } from '../../api/hooks/useReviewWarning';
import { useWarnings } from '../../api/hooks/useWarnings';
import { warningLabels, warningReviewDisplay } from '../../display';
import { applyApiErrors } from '../../formErrors';
import { warningReviewSchema, type WarningReviewInput } from '../../schema';
import type { Warning, WarningReview } from '../../types';

const REVIEWS = (['no_problem', 'not_sure', 'concern'] satisfies WarningReview[]).map((value) => ({
  value,
  label: warningReviewDisplay[value].label,
}));

export function WarningsPanel({ applicationId, canReview }: { applicationId: string; canReview: boolean }) {
  const warnings = useWarnings(applicationId);
  return (
    <Panel aria-labelledby="warnings-title">
      <h2 id="warnings-title">Warnings</h2>
      <AsyncContent
        data={warnings.data}
        error={warnings.error}
        onRetry={() => void warnings.refetch()}
        loadingLabel="Loading the warnings…"
      >
        {({ items, to_check: toCheck }) =>
          items.length ? (
            <>
              <p>
                {toCheck ? `${plural(toCheck, 'warning')} to check.` : 'Every warning was checked.'} A warning rejects
                nobody by itself.
              </p>
              <ul className="flex flex-col gap-3">
                {items.map((item) => (
                  <WarningRow key={item.id} warning={item} canReview={canReview} />
                ))}
              </ul>
            </>
          ) : (
            <p className="text-muted-foreground">Nothing was noted.</p>
          )
        }
      </AsyncContent>
    </Panel>
  );
}

function WarningRow({ warning, canReview }: { warning: Warning; canReview: boolean }) {
  const [isOpen, setIsOpen] = useState(false);
  const { review } = warning;
  const details = [
    `${labelOf(stepLabels, warning.step_kind)}, try ${warning.attempt_number}`,
    warning.place,
    formatDateTime(warning.happened_at),
    warning.seconds !== null && plural(warning.seconds, 'second'),
    warning.characters !== null && plural(warning.characters, 'character'),
  ];

  return (
    <li className="flex min-w-0 flex-col gap-2 rounded-lg border p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <strong>{warningLabels[warning.type]}</strong>
        <Badge variant={review ? warningReviewDisplay[review].variant : 'warning'}>
          {review ? warningReviewDisplay[review].label : 'To check'}
        </Badge>
      </div>
      <p className="text-muted-foreground">{details.filter(Boolean).join('. ')}</p>
      <p className="wrap-break-word">
        {warning.explanation ? <>They say: {warning.explanation}</> : 'They did not explain it.'}
      </p>
      {review && (
        <p className="wrap-break-word text-muted-foreground">
          {[warning.reviewed_by, warning.reviewed_at && formatDateTime(warning.reviewed_at)].filter(Boolean).join(', ')}
          {warning.review_note && `: ${warning.review_note}`}
        </p>
      )}
      {canReview &&
        (isOpen ? (
          <ReviewForm warning={warning} onDone={() => setIsOpen(false)} />
        ) : (
          <Button type="button" variant="outline" size="sm" className="self-start" onClick={() => setIsOpen(true)}>
            {review ? 'Change' : 'Check'}
            <span className="sr-only">: {warningLabels[warning.type]}</span>
          </Button>
        ))}
    </li>
  );
}

function ReviewForm({ warning, onDone }: { warning: Warning; onDone: () => void }) {
  const save = useReviewWarning();
  const form = useForm<WarningReviewInput>({
    resolver: zodResolver(warningReviewSchema),
    mode: 'all',
    defaultValues: { review: warning.review ?? '', note: warning.review_note ?? '' },
  });

  const submit = async ({ review, note }: WarningReviewInput) => {
    if (!review) return;
    try {
      await save.mutateAsync({ id: warning.id, review, note });
      onDone();
      notify.success('Saved.');
    } catch (error) {
      applyApiErrors(error, { review: 'review', note: 'note' }, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <div className="flex flex-col gap-3">
            <SelectField<WarningReviewInput> name="review" label="What do you think?" options={REVIEWS} required />
            <TextAreaField<WarningReviewInput>
              name="note"
              label="Note"
              description="Needed for a concern. Only your team sees it."
              rows={2}
            />
            <FormError />
            <div className="flex flex-wrap gap-3">
              <SubmitButton pendingLabel="Saving…">Save</SubmitButton>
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
