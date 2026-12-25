'use client';

import { CircleAlertIcon, LoaderCircleIcon, MailOpenIcon } from 'lucide-react';
import { useEffect, useState, type ReactNode } from 'react';

import { Alert, AlertDescription } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';

import { useForgotPassword } from '../api/hooks/useForgotPassword';
import { AuthStatus } from './authStatus';

// The API sends at most one email a minute and ignores the rest without saying so.
const RESEND_AFTER_SECONDS = 60;

/** The same words whether or not the email has an account, so that nobody can find out which. */
export function ResetLinkSent({ email, children }: { email: string; children: ReactNode }) {
  const resend = useForgotPassword();
  const [secondsLeft, setSecondsLeft] = useState(RESEND_AFTER_SECONDS);

  useEffect(() => {
    if (secondsLeft === 0) return;
    const timer = setTimeout(() => setSecondsLeft(secondsLeft - 1), 1000);
    return () => clearTimeout(timer);
  }, [secondsLeft]);

  return (
    <AuthStatus
      icon={<MailOpenIcon />}
      title="Check your email"
      description="If the address has an account, a link is on its way. It works for 30 minutes."
    >
      {resend.error && (
        <Alert variant="destructive" className="text-start">
          <CircleAlertIcon aria-hidden />
          <AlertDescription>{resend.error.message}</AlertDescription>
        </Alert>
      )}
      <Button
        type="button"
        variant="outline"
        className="w-full tabular-nums"
        disabled={secondsLeft > 0 || resend.isPending}
        aria-busy={resend.isPending}
        onClick={() => resend.mutate({ email }, { onSuccess: () => setSecondsLeft(RESEND_AFTER_SECONDS) })}
      >
        {resend.isPending && <LoaderCircleIcon aria-hidden className="animate-spin motion-reduce:animate-none" />}
        {secondsLeft > 0 ? `Send it again in ${secondsLeft} s` : 'Send it again'}
      </Button>
      <p role="status" className="sr-only">
        {resend.isSuccess ? 'Sent again.' : ''}
      </p>
      {children}
    </AuthStatus>
  );
}
