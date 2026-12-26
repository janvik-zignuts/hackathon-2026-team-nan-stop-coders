'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import Link from 'next/link';
import { useEffect } from 'react';
import { FormProvider, useForm } from 'react-hook-form';

import { AsyncContent } from '@/components/asyncContent';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { Initials } from '@/components/initials';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { formatDateTime } from '@/lib/formatDate';
import { hasLeftTooOften } from '@/lib/hooks/useLeaveLimit';
import { closeFullScreen } from '@/lib/hooks/useScreenLock';
import { notify } from '@/lib/notify';
import { stepLabels, stepWords, type StepKind } from '@/lib/roundKind';

import { useExplainWarnings } from '../../api/hooks/useExplainWarnings';
import { useOwnWarnings } from '../../api/hooks/useOwnWarnings';
import { errorText, warningLabels } from '../../display';
import { explanationsSchema, type ExplanationsInput } from '../../schema';
import type { Attempt, OwnWarnings } from '../../types';

export function FinishedStep({ attempt, company }: { attempt: Attempt; company: string }) {
  const warnings = useOwnWarnings(attempt.id);
  useEffect(() => {
    void closeFullScreen();
  }, []);

  return (
    <>
      {hasLeftTooOften(attempt.id) && (
        <Panel tone="sun">
          <p>
            You left the {stepWords[attempt.kind]} more than once, so we submitted it for you. What was saved counts.
          </p>
        </Panel>
      )}
      <AsyncContent
        data={warnings.data}
        error={warnings.error}
        onRetry={() => void warnings.refetch()}
        loadingLabel="Saving your step…"
      >
        {({ items, warnings_explained: isExplained }) =>
          items.length > 0 && !isExplained ? (
            <Explain attemptId={attempt.id} items={items} />
          ) : (
            <Done kind={attempt.kind} company={company} />
          )
        }
      </AsyncContent>
    </>
  );
}

const detailsOf = ({ seconds, characters, place }: OwnWarnings['items'][number]) =>
  [place, seconds !== null && `${seconds} seconds`, characters !== null && `${characters} characters`]
    .filter(Boolean)
    .join(', ');

function Explain({ attemptId, items }: { attemptId: string; items: OwnWarnings['items'] }) {
  const explain = useExplainWarnings(attemptId);
  const form = useForm<ExplanationsInput>({
    resolver: zodResolver(explanationsSchema),
    mode: 'all',
    defaultValues: { items: items.map((item) => ({ warningId: item.id, text: '' })) },
  });
  const warnings = useOwnWarnings(attemptId);

  const send = async (explanations: { warning_id: string; text: string }[]) => {
    try {
      await explain.mutateAsync(explanations);
    } catch (error) {
      form.setError('root.server', { message: errorText(error) });
      return;
    }
    if (explanations.length) notify.success('Sent.');
    await warnings.refetch();
  };

  return (
    <>
      <div className="flex flex-col gap-2">
        <h1>Your answers are saved. Do you want to explain anything?</h1>
        <p className="text-lg">
          The browser made these notes. They do not reject you by themselves: a person looks at them. A short
          explanation helps, and you can skip it. You can only send it once.
        </p>
      </div>
      <FormProvider {...form}>
        <form
          method="post"
          noValidate
          onSubmit={form.handleSubmit(({ items: written }) =>
            send(written.filter(({ text }) => text).map(({ warningId, text }) => ({ warning_id: warningId, text }))),
          )}
        >
          <FormFields>
            <div className="flex flex-col gap-4">
              <ul className="flex flex-col gap-4">
                {items.map((item, index) => (
                  <Panel key={item.id} as="div" role="listitem">
                    <div>
                      <strong>{warningLabels[item.type]}</strong>
                      <p className="text-muted-foreground">
                        {[formatDateTime(item.happened_at), detailsOf(item)].filter(Boolean).join('. ')}
                      </p>
                    </div>
                    <TextAreaField<ExplanationsInput>
                      name={`items.${index}.text`}
                      label="What happened?"
                      isOptional
                      rows={2}
                    />
                  </Panel>
                ))}
              </ul>
              <FormError />
              <div className="flex flex-wrap gap-3">
                <SubmitButton pendingLabel="Sending…" className="max-sm:w-full">
                  Send and finish
                </SubmitButton>
                <Button
                  type="button"
                  variant="outline"
                  className="max-sm:w-full"
                  disabled={explain.isPending}
                  onClick={() => void send([])}
                >
                  Skip
                </Button>
              </div>
            </div>
          </FormFields>
        </form>
      </FormProvider>
    </>
  );
}

function Done({ kind, company }: { kind: StepKind; company: string }) {
  const next = [
    {
      title: kind === 'work_task' ? 'Your work is scored' : 'Your answers are scored',
      text: 'Every score comes with a reason.',
    },
    { title: 'A person reads your report', text: `The hiring team at ${company} decides, not the AI.` },
    {
      title: 'You hear from them',
      text: 'They write to the email on your application, also when another round opens.',
    },
  ];
  return (
    <>
      <div className="flex flex-col gap-2">
        <p>{stepLabels[kind]} finished</p>
        <h1>Well done. That is everything</h1>
        <p className="text-lg">
          {kind === 'work_task' ? 'Your work is' : 'Your answers are'} saved and sent to {company}. You can close this
          page.
        </p>
      </div>
      <Panel aria-labelledby="next-title">
        <h2 id="next-title">What happens next</h2>
        <ol className="flex flex-col gap-4">
          {next.map(({ title, text }, index) => (
            <li key={title} className="flex items-center gap-3">
              <Initials>{index + 1}</Initials>
              <div className="min-w-0">
                <strong>{title}</strong>
                <p>{text}</p>
              </div>
            </li>
          ))}
        </ol>
      </Panel>
      <Button className="self-start max-sm:w-full" nativeButton={false} render={<Link href="/candidate" />}>
        Go to my application
      </Button>
    </>
  );
}
