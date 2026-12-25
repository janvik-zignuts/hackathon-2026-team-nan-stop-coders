'use client';

import { CircleCheckIcon, LoaderCircleIcon, TriangleAlertIcon } from 'lucide-react';

import { Button } from '@/components/ui/button';

import { useInterviewSession } from '../api/hooks/useInterviewSession';
import type { InterviewInfo } from '../types';
import { MessageScreen } from './messageScreen';

/** After the call. It says "saved" only when the server says so. */
export function ResultScreen({ info }: { info: InterviewInfo }) {
  const { data: session, error, refetch } = useInterviewSession({ untilSaved: true });

  if (error && !session) {
    return (
      <MessageScreen
        role="alert"
        icon={<TriangleAlertIcon />}
        title="We could not check your interview"
        text="Check your connection and try again. This does not change your interview."
      >
        <Button type="button" onClick={() => void refetch()}>
          Try again
        </Button>
      </MessageScreen>
    );
  }
  if (info.state === 'stopped' || session?.status === 'failed' || session?.status === 'no_show') {
    return (
      <MessageScreen
        role="alert"
        icon={<TriangleAlertIcon />}
        title="Your interview stopped early"
        text={`What you said so far is kept. ${info.company} will tell you what happens next. The stop itself is not counted against you.`}
      />
    );
  }
  if (session?.is_saved || (session && session.status === null)) {
    return (
      <MessageScreen
        icon={<CircleCheckIcon />}
        title={`Well done, ${info.first_name}. That is everything`}
        text={
          session.is_saved
            ? `Your answers are saved and sent to ${info.company}. You can close this page.`
            : 'You can close this page.'
        }
      >
        <p className="rounded-lg bg-muted px-4 py-3">{info.next_steps}</p>
      </MessageScreen>
    );
  }
  return (
    <MessageScreen
      role="status"
      isWaiting
      icon={<LoaderCircleIcon className="animate-spin motion-reduce:animate-none" />}
      title="Sending your answers…"
      text="Keep this page open for a moment."
    />
  );
}
