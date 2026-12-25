'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useState } from 'react';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { LineList } from '@/components/lineList';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { formatDateTime } from '@/lib/formatDate';
import { notify } from '@/lib/notify';
import { plural } from '@/lib/plural';

import { useReviewCheck } from '../api/hooks/useReviewCheck';
import { checkLabel, checkReviewDisplay } from '../display';
import { createCheckReviewSchema, type CheckReviewInput } from '../schema';
import type { CheckReview, Report, ReportCheck } from '../types';

const REVIEWS = (['no_problem', 'not_sure', 'concern'] satisfies CheckReview[]).map((value) => ({
  value,
  label: checkReviewDisplay[value].label,
}));

/** What was noticed during the rounds. It is kept apart from the score, and is never called cheating. */
export function CheckList({ checks, hints_used: hints }: Pick<Report, 'checks' | 'hints_used'>) {
  if (!checks.length && !hints) return <p className="text-muted-foreground">Nothing was noted during the rounds.</p>;
  return (
    <LineList>
      {checks.map((check) => (
        <CheckRow key={check.id} check={check} />
      ))}
      {hints > 0 && (
        <li className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
          <div>
            <strong>Hints used: {hints}</strong>
            <p>Asking for a hint is not a fault.</p>
          </div>
          <Badge variant="secondary">Note only</Badge>
        </li>
      )}
    </LineList>
  );
}

function CheckRow({ check }: { check: ReportCheck }) {
  const [isOpen, setIsOpen] = useState(false);
  const { review } = check;
  const label = checkLabel(check.code);
  return (
    <li className="flex min-w-0 flex-col gap-3">
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
        <div className="min-w-0 flex-[1_1_15rem] wrap-break-word">
          <strong className="tabular-nums">
            {label}, {formatDateTime(check.happened_at)}
          </strong>
          <p>
            {[check.detail, check.seconds !== null && `For ${plural(check.seconds, 'second')}`]
              .filter(Boolean)
              .map((part) => `${String(part).replace(/\.$/, '')}. `)}
            It does not change the score.
          </p>
          {check.explanation && <p>They say: {check.explanation}</p>}
          {check.review_note && <p className="text-muted-foreground">Your team: {check.review_note}</p>}
        </div>
        <Badge variant={review ? checkReviewDisplay[review].variant : 'warning'}>
          {review ? checkReviewDisplay[review].label : 'To check'}
        </Badge>
      </div>
      {isOpen ? (
        <ReviewForm check={check} onDone={() => setIsOpen(false)} />
      ) : (
        <Button type="button" variant="outline" className="self-start print:hidden" onClick={() => setIsOpen(true)}>
          {review ? 'Change' : 'Check this'}
          <span className="sr-only">: {label}</span>
        </Button>
      )}
    </li>
  );
}

function ReviewForm({ check, onDone }: { check: ReportCheck; onDone: () => void }) {
  const save = useReviewCheck();
  const needsNote = check.source === 'warning';
  const form = useForm<CheckReviewInput>({
    resolver: zodResolver(createCheckReviewSchema(needsNote)),
    mode: 'all',
    defaultValues: { review: check.review ?? '', note: check.review_note ?? '' },
  });

  const submit = async ({ review, note }: CheckReviewInput) => {
    if (!review) return;
    try {
      await save.mutateAsync({ check, review, note });
      notify.success('Saved.');
      onDone();
    } catch (error) {
      applyServerErrors(error, ['review', 'note'], form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate className="max-w-xl" onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <div className="flex flex-col gap-4">
            <SelectField<CheckReviewInput>
              name="review"
              label="What do you think?"
              options={REVIEWS}
              deps={['note']}
              required
            />
            <TextAreaField<CheckReviewInput>
              name="note"
              label="Note"
              rows={2}
              description={`${needsNote ? 'Needed for a concern. ' : ''}Only your team sees it.`}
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
