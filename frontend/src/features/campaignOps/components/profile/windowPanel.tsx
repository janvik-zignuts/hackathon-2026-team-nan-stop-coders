'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useState } from 'react';
import { FormProvider, useForm, useWatch } from 'react-hook-form';

import { AsyncContent } from '@/components/asyncContent';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { OptionCard } from '@/components/optionCard';
import { Panel } from '@/components/panel';
import { ProctoringOption } from '@/components/proctoringOption';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatDateTime } from '@/lib/formatDate';
import { useProctoringOptions } from '@/lib/hooks/useProctoringOptions';
import { notify } from '@/lib/notify';
import { isCall } from '@/lib/roundKind';

import { useInterviewWindow } from '../../api/hooks/useInterviewWindow';
import { useSaveWindow } from '../../api/hooks/useSaveWindow';
import { canUseCamera, PROCTORING_NOT_SAVED, toTimeWindow, WINDOW_ERRORS } from '../../display';
import { applyApiErrors } from '../../formErrors';
import { windowSchema, type WindowFormInput } from '../../schema';
import type { ApplicationDetail } from '../../types';
import { MessageField } from '../messageField';
import { WindowFields } from '../windowFields';

const STATES = {
  upcoming: { label: 'Not open yet', variant: 'secondary' },
  open: { label: 'Open now', variant: 'success' },
  passed: { label: 'Over', variant: 'warning' },
} as const;

/** When the candidate can join the AI interview or the group discussion. Shown only while it is their current step. */
export function WindowPanel({ application }: { application: ApplicationDetail }) {
  if (!isCall(application.stage)) return null;
  return <InterviewTime application={application} />;
}

function InterviewTime({ application }: { application: ApplicationDetail }) {
  const isDiscussion = application.stage === 'group_discussion';
  const time = useInterviewWindow(application.id);
  const [isEditing, setIsEditing] = useState(false);

  return (
    <Panel aria-labelledby="window-title">
      <h2 id="window-title">{isDiscussion ? 'Discussion time' : 'Interview time'}</h2>
      <AsyncContent
        data={time.data}
        error={time.error}
        onRetry={() => void time.refetch()}
        loadingLabel="Loading the time…"
      >
        {({ window: current }) => (
          <>
            {current ? (
              <>
                <Badge variant={STATES[current.state].variant}>{STATES[current.state].label}</Badge>
                <p>
                  From <strong>{formatDateTime(current.starts_at)}</strong> to{' '}
                  <strong>{formatDateTime(current.ends_at)}</strong>, your time.
                </p>
                <p className="text-muted-foreground">
                  The candidate reads: {formatDateTime(current.starts_at, current.time_zone)} to{' '}
                  {formatDateTime(current.ends_at, current.time_zone)}.
                </p>
                {current.new_time_request && (
                  <p className="rounded-lg bg-sun-soft p-3 wrap-break-word text-sun-foreground">
                    They ask for another time: {current.new_time_request}
                  </p>
                )}
              </>
            ) : (
              <p>No time was offered yet.</p>
            )}
            {application.allowed.can_update &&
              (isEditing ? (
                <WindowForm application={application} isFirst={!current} onDone={() => setIsEditing(false)} />
              ) : (
                <Button type="button" variant="outline" onClick={() => setIsEditing(true)}>
                  {current ? 'Offer a new time' : 'Offer a time'}
                </Button>
              ))}
          </>
        )}
      </AsyncContent>
    </Panel>
  );
}

type WindowFormProps = { application: ApplicationDetail; isFirst: boolean; onDone: () => void };

function WindowForm({ application, isFirst, onDone }: WindowFormProps) {
  const { id: applicationId, stage } = application;
  const firstTemplate = stage === 'group_discussion' ? 'discussion_next' : 'interview_invite';
  const save = useSaveWindow(applicationId);
  const proctoring = useProctoringOptions();
  const canProctor = proctoring.data?.can_proctor;
  // A new time keeps the proctoring that the interview already has.
  const hasProctoring = isFirst && canUseCamera(application);
  const form = useForm<WindowFormInput>({
    resolver: zodResolver(windowSchema),
    mode: 'all',
    defaultValues: { startsAt: '', endsAt: '', notify: true, message: '', isProctored: false },
  });
  const isNotifying = useWatch({ control: form.control, name: 'notify' });

  const submit = async ({ notify: shouldNotify, message, isProctored, ...times }: WindowFormInput) => {
    try {
      const { message_queued: isQueued, isProctoringSaved } = await save.mutateAsync({
        ...toTimeWindow(times),
        notify: shouldNotify,
        ...(shouldNotify && message && { message }),
        ...(hasProctoring && canProctor && { isProctored }),
      });
      notify.success(isQueued ? 'Saved. The candidate gets an email.' : 'Saved. No email was sent.');
      if (!isProctoringSaved) notify.warning(PROCTORING_NOT_SAVED);
      onDone();
    } catch (error) {
      applyApiErrors(error, { ...WINDOW_ERRORS, message: 'message' }, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <div className="flex flex-col gap-4">
            <WindowFields<WindowFormInput> />
            {hasProctoring && (
              <ProctoringOption
                {...form.register('isProctored')}
                canProctor={canProctor}
                hasError={!!proctoring.error}
              />
            )}
            <OptionCard {...form.register('notify')}>Send the candidate an email</OptionCard>
            {isNotifying && (
              <MessageField<WindowFormInput>
                applicationId={applicationId}
                template={isFirst ? firstTemplate : 'new_time'}
                hasWindow
              />
            )}
            <FormError />
            <div className="flex flex-wrap gap-3">
              <SubmitButton pendingLabel="Saving…">Save time</SubmitButton>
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
