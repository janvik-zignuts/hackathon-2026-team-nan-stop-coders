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
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatDateTime } from '@/lib/formatDate';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { notify } from '@/lib/notify';

import { useInterviewEvents } from '../api/hooks/useInterviewEvents';
import { useReviewEvent } from '../api/hooks/useReviewEvent';
import { EVENT_REVIEWS, eventLabel } from '../display';
import { eventReviewSchema, type EventReviewFormInput } from '../schema';
import type { EventReview, InterviewEvent } from '../types';

const REVIEWS = (['no_problem', 'not_sure', 'concern'] satisfies EventReview[]).map((value) => ({
  value,
  label: EVENT_REVIEWS[value].label,
}));

/** What the page and the interviewers noticed. Notes to look at, never proof, and they change no mark. */
export function EventsView({ interviewId }: { interviewId: string }) {
  const events = useInterviewEvents(interviewId);
  return (
    <AsyncContent
      data={events.data}
      error={events.error}
      onRetry={() => void events.refetch()}
      loadingLabel="Loading the notes…"
    >
      {(items) => {
        const toReview = items.filter(({ type }) => type === 'integrity');
        const others = items.filter(({ type }) => type !== 'integrity');
        if (items.length === 0) return <p className="text-muted-foreground">Nothing was noted.</p>;
        return (
          <>
            <p>These are notes, not proof. They change no mark, and there is often a simple reason.</p>
            {toReview.length > 0 && (
              <section className="flex flex-col gap-3">
                <h3>To look at</h3>
                <ul className="flex flex-col gap-3">
                  {toReview.map((event) => (
                    <ReviewableEvent key={event.id} interviewId={interviewId} event={event} />
                  ))}
                </ul>
              </section>
            )}
            {others.length > 0 && (
              <details>
                <summary className="min-h-11 cursor-pointer py-2.5 font-bold text-primary">
                  Everything else in the call ({others.length})
                </summary>
                <ul className="flex flex-col gap-2 pt-2">
                  {others.map(({ id, category, detail, happened_at }) => (
                    <li key={id} className="wrap-anywhere">
                      <span className="text-muted-foreground">{formatDateTime(happened_at)}:</span>{' '}
                      {eventLabel(category)}
                      {detail && `. ${detail}`}
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </>
        );
      }}
    </AsyncContent>
  );
}

function ReviewableEvent({ interviewId, event }: { interviewId: string; event: InterviewEvent }) {
  const [isOpen, setIsOpen] = useState(false);
  const { review, review_note, reviewed_at, category, detail, happened_at } = event;
  const badge = review ? EVENT_REVIEWS[review] : ({ label: 'To check', variant: 'warning' } as const);
  return (
    <li className="flex min-w-0 flex-col gap-2 rounded-lg border p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <strong>{eventLabel(category)}</strong>
        <Badge variant={badge.variant}>{badge.label}</Badge>
      </div>
      <p className="wrap-anywhere text-muted-foreground">
        {formatDateTime(happened_at)}
        {detail && `. ${detail}`}
      </p>
      {review && (review_note || reviewed_at) && (
        <p className="wrap-anywhere text-muted-foreground">
          {reviewed_at && `Checked ${formatDateTime(reviewed_at)}`}
          {review_note && `: ${review_note}`}
        </p>
      )}
      {isOpen ? (
        <ReviewForm interviewId={interviewId} event={event} onDone={() => setIsOpen(false)} />
      ) : (
        <Button type="button" variant="outline" size="sm" className="self-start" onClick={() => setIsOpen(true)}>
          {review ? 'Change' : 'Check'}
          <span className="sr-only">: {eventLabel(category)}</span>
        </Button>
      )}
    </li>
  );
}

type ReviewFormProps = { interviewId: string; event: InterviewEvent; onDone: () => void };

function ReviewForm({ interviewId, event, onDone }: ReviewFormProps) {
  const save = useReviewEvent(interviewId);
  const form = useForm<EventReviewFormInput>({
    resolver: zodResolver(eventReviewSchema),
    mode: 'all',
    defaultValues: { review: event.review ?? '', note: event.review_note ?? '' },
  });

  const submit = async ({ review, note }: EventReviewFormInput) => {
    if (!review) return;
    try {
      await save.mutateAsync({ eventId: event.id, review, note });
      notify.success('Saved.');
      onDone();
    } catch (error) {
      applyServerErrors(error, ['review', 'note'], form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <div className="flex flex-col gap-3">
            <SelectField<EventReviewFormInput> name="review" label="What do you think?" options={REVIEWS} required />
            <TextAreaField<EventReviewFormInput>
              name="note"
              label="Note"
              description="Only your team sees it."
              isOptional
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
