'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { addHours, format, isValid, parseISO } from 'date-fns';
import { useEffect, useEffectEvent, useState } from 'react';
import { FormProvider, useForm, useFormContext, useFormState, useWatch } from 'react-hook-form';

import { AsyncContent } from '@/components/asyncContent';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { Note } from '@/components/note';
import { OptionCard } from '@/components/optionCard';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useInviteContext } from '../api/hooks/useInviteContext';
import { useProctoringOptions } from '../api/hooks/useProctoringOptions';
import { inviteSchema, MAX_WINDOW_HOURS, type InviteFormInput } from '../schema';
import type { InvitationInput } from '../types';
import { JobSkillsSetup } from './jobSkillsSetup';

/** What a `datetime-local` input holds. */
const toInput = (date: Date) => format(date, "yyyy-MM-dd'T'HH:mm");

const MINUTES = [10, 15, 20, 30, 45, 60, 90].map((value) => ({ value: String(value), label: `${value} minutes` }));
const FIELDS = ['starts_at', 'ends_at', 'minutes'] as const;

type InviteFormProps = {
  applicationId: string;
  isCampaign?: boolean;
  onSubmit: (input: InvitationInput) => Promise<unknown>;
};

export function InviteForm({ applicationId, isCampaign, onSubmit }: InviteFormProps) {
  const context = useInviteContext(applicationId, !isCampaign);
  if (isCampaign) return <Fields isCampaign onSubmit={onSubmit} />;
  return (
    <AsyncContent
      data={context.data}
      error={context.error}
      onRetry={() => void context.refetch()}
      loadingLabel="Loading the skills of the job…"
    >
      {({ job, skills, candidateSkills, ...context }) =>
        !context.isCampaign && job && skills.length === 0 ? (
          <JobSkillsSetup applicationId={applicationId} job={job} suggestions={candidateSkills} />
        ) : (
          <Fields isCampaign={context.isCampaign} onSubmit={onSubmit} />
        )
      }
    </AsyncContent>
  );
}

function toInvitation(values: InviteFormInput): InvitationInput {
  const { hasTimes, starts_at, ends_at, minutes, isProctored } = values;
  const proctoring = { is_enabled: isProctored };
  if (!hasTimes) return { proctoring };
  return {
    starts_at: new Date(starts_at).toISOString(),
    ends_at: new Date(ends_at).toISOString(),
    time_zone: Intl.DateTimeFormat().resolvedOptions().timeZone,
    minutes: Number(minutes),
    proctoring,
  };
}

type FieldsProps = { isCampaign: boolean; onSubmit: InviteFormProps['onSubmit'] };

function Fields({ isCampaign, onSubmit }: FieldsProps) {
  const form = useForm<InviteFormInput>({
    resolver: zodResolver(inviteSchema),
    mode: 'all',
    defaultValues: {
      hasTimes: !isCampaign,
      starts_at: toInput(new Date()),
      ends_at: toInput(addHours(new Date(), MAX_WINDOW_HOURS)),
      minutes: '30',
      isProctored: false,
    },
  });

  const submit = async (values: InviteFormInput) => {
    try {
      await onSubmit(toInvitation(values));
    } catch (error) {
      applyServerErrors(error, FIELDS, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <div className="flex flex-col gap-4 pb-4">
            {isCampaign ? (
              <Note>The time, the length and the questions come from the campaign.</Note>
            ) : (
              <>
                <TimeFields />
                <SelectField<InviteFormInput> name="minutes" label="Length" options={MINUTES} required />
              </>
            )}
            <ProctoringOption />
            <FormError />
          </div>
          <Footer />
        </FormFields>
      </form>
    </FormProvider>
  );
}

/** The two times depend on each other, so a change of one checks both. */
function TimeFields() {
  const { trigger } = useFormContext<InviteFormInput>();
  const [startsAt, endsAt] = useWatch<InviteFormInput, ['starts_at', 'ends_at']>({ name: ['starts_at', 'ends_at'] });
  const [now] = useState(() => toInput(new Date()));

  const check = useEffectEvent(() => void trigger(['starts_at', 'ends_at']));
  useEffect(() => check(), [startsAt, endsAt]);

  // The calendar of "Closes" offers only what fits. "Opens" stays free, or nobody could move both to another week.
  const opens = parseISO(startsAt);
  const latestEnd = isValid(opens) ? toInput(addHours(opens, MAX_WINDOW_HOURS)) : undefined;
  return (
    <>
      <p>
        When can they join? Times are in your time zone. They can start at any moment in between, for at most{' '}
        {MAX_WINDOW_HOURS} hours.
      </p>
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField<InviteFormInput> name="starts_at" type="datetime-local" label="Opens" min={now} required />
        <TextField<InviteFormInput>
          name="ends_at"
          type="datetime-local"
          label="Closes"
          min={latestEnd && startsAt}
          max={latestEnd}
          required
        />
      </div>
    </>
  );
}

function Footer() {
  const { isSubmitting } = useFormState<InviteFormInput>();
  return (
    <ModalFooter isBusy={isSubmitting}>
      <ModalCancel />
      <SubmitButton pendingLabel="Creating…">Create link</SubmitButton>
    </ModalFooter>
  );
}

/** Off until the server says that it can check a camera. */
function ProctoringOption() {
  const { register } = useFormContext<InviteFormInput>();
  const { data, error } = useProctoringOptions();
  let description =
    'We ask the candidate to agree. Then software looks at their camera and notes things such as a second person or a phone, for you to review. They can say no and still take the interview.';
  if (error) description = 'We could not load this option. Close this window and open it again to try once more.';
  else if (data && !data.can_proctor) description = 'This server is not set up for camera checks.';
  return (
    <OptionCard {...register('isProctored')} disabled={!data?.can_proctor} description={description}>
      Enable proctoring
    </OptionCard>
  );
}
