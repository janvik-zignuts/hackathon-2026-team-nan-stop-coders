'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { CircleAlertIcon } from 'lucide-react';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { FieldGroup } from '@/components/ui/field';
import { ApiError } from '@/lib/api/errors';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useOpenInvitation } from '../api/hooks/useOpenInvitation';
import { getInvitationTitle } from '../refusals';
import { joinFields, joinSchema, type JoinInput, type JoinValues } from '../schema';
import { InterviewersAtTable } from './interviewArt';
import { LobbyBand } from './lobbyBand';

/** Refusals with their own title. A code that does not exist is shown on the field instead. */
function getRefusal(error: unknown): { title: string; text: string } | null {
  if (!(error instanceof ApiError) || error.reason === 'not_found') return null;
  if (error.status === 429) {
    return { title: 'Too many tries', text: 'Please wait a few minutes, then type your code again.' };
  }
  const title = getInvitationTitle(error.reason, 'code');
  return title ? { title, text: error.message } : null;
}

export function JoinForm() {
  const openInvitation = useOpenInvitation();
  const form = useForm<JoinInput, unknown, JoinValues>({
    resolver: zodResolver(joinSchema),
    defaultValues: { code: '' },
    mode: 'all',
  });

  const onSubmit = async ({ code }: JoinValues) => {
    try {
      await openInvitation.mutateAsync(code);
    } catch (error) {
      if (error instanceof ApiError && error.reason === 'not_found') {
        const message = `${getInvitationTitle(error.reason, 'code')}. Check it, or use the link in your invitation.`;
        form.setError('code', { type: 'server', message });
      } else if (!getRefusal(error)) {
        applyServerErrors(error, joinFields, form.setError);
      }
    }
  };

  const refusal = getRefusal(openInvitation.error);
  return (
    <div className="my-auto grid grid-cols-[minmax(0,1fr)] items-center gap-9 panel:grid-cols-[repeat(2,minmax(0,1fr))] panel:gap-12 lg:gap-16">
      <div className="flex min-w-0 flex-col gap-6">
        <div className="space-y-2">
          <h1>Join your interview</h1>
          <p className="text-lg">Type the code from your invitation. You do not need an account.</p>
        </div>
        <FormProvider {...form}>
          <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
            <FormFields>
              <FieldGroup>
                {refusal ? (
                  <Alert variant="destructive">
                    <CircleAlertIcon aria-hidden />
                    <AlertTitle>{refusal.title}</AlertTitle>
                    <AlertDescription>{refusal.text}</AlertDescription>
                  </Alert>
                ) : (
                  <FormError />
                )}
                <TextField<JoinInput>
                  name="code"
                  label="Invitation code"
                  description="Six letters and numbers, for example K7M2QP."
                  autoComplete="off"
                  autoCapitalize="characters"
                  autoCorrect="off"
                  spellCheck={false}
                  maxLength={12}
                  containerClassName="max-w-90"
                  className="h-16 text-3xl font-extrabold tracking-widest uppercase tabular-nums"
                  required
                />
                <SubmitButton size="lg" className="self-start" pendingLabel="Checking…">
                  Continue
                </SubmitButton>
              </FieldGroup>
            </FormFields>
          </form>
        </FormProvider>
        <p className="text-muted-foreground">
          No code? Open the link in your invitation. It opens your interview directly.
        </p>
      </div>
      <LobbyBand
        aria-labelledby="join-interviewers"
        className="flex flex-col gap-4 px-6 pt-7 panel:gap-6 panel:px-9 panel:pt-10"
      >
        <h2 id="join-interviewers">One calm conversation</h2>
        <p className="text-lg">Your interviewers are AI. Only one speaks at a time.</p>
        <InterviewersAtTable className="mx-auto max-w-115" />
      </LobbyBand>
    </div>
  );
}
