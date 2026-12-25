'use client';

import { LoaderCircleIcon, TriangleAlertIcon } from 'lucide-react';
import dynamic from 'next/dynamic';
import { useState } from 'react';

import { Steps } from '@/components/steps';
import { Button } from '@/components/ui/button';
import { ApiError } from '@/lib/api/errors';

import { useInterview } from '../api/hooks/useInterview';
import { useInterviewSession } from '../api/hooks/useInterviewSession';
import { useJoinInterview } from '../api/hooks/useJoinInterview';
import type { Devices, InterviewInfo, JoinDetails, SavedChatMessage } from '../types';
import { ComputerStep } from './computerStep';
import { ConsentStep } from './consentStep';
import { InterviewShell } from './interviewShell';
import { JoinForm } from './joinForm';
import { MessageScreen } from './messageScreen';
import { ResultScreen } from './resultScreen';
import { WaitingStep } from './waitingStep';

const loader = (title: string) => (
  <InterviewShell>
    <MessageScreen
      role="status"
      isWaiting
      icon={<LoaderCircleIcon className="animate-spin motion-reduce:animate-none" />}
      title={title}
      text="This takes a moment."
    />
  </InterviewShell>
);

// The call code is large and only works in a browser, so it loads when the candidate enters the room.
const RoomSection = dynamic(() => import('./roomSection').then((module) => module.RoomSection), {
  ssr: false,
  loading: () => loader('Opening the room…'),
});

const STEPS = ['How it works', 'Test your computer', 'Interview'];

/** Finds out where the candidate is, from the code to the result. The cookie says who they are. */
export function InterviewSection() {
  const { data: info, error, refetch, dataUpdatedAt } = useInterview();

  // Checked first: a cookie that ended wins over earlier data.
  if (error instanceof ApiError && error.status === 401) {
    return (
      <InterviewShell>
        <JoinForm />
      </InterviewShell>
    );
  }
  if (info) {
    return (
      <InterviewFlow info={info} clockOffsetMs={Date.parse(info.server_now) - dataUpdatedAt} onRefresh={refetch} />
    );
  }
  if (error) {
    return (
      <InterviewShell>
        <MessageScreen
          role="alert"
          icon={<TriangleAlertIcon />}
          title="We couldn't load your interview"
          text={error.message}
        >
          <Button type="button" onClick={() => void refetch()}>
            Try again
          </Button>
        </MessageScreen>
      </InterviewShell>
    );
  }
  return loader('Loading your interview…');
}

type InterviewFlowProps = { info: InterviewInfo; clockOffsetMs: number; onRefresh: () => unknown };
type Call = { details: JoinDetails; history: SavedChatMessage[] };

function InterviewFlow({ info, clockOffsetMs, onRefresh }: InterviewFlowProps) {
  const join = useJoinInterview();
  const session = useInterviewSession();
  const [devices, setDevices] = useState<Devices | null>(null);
  const [call, setCall] = useState<Call | null>(null);
  const [hasEnded, setHasEnded] = useState(false);

  const enter = async () => {
    try {
      const details = await join.mutateAsync();
      // The chat so far. Without it the call still works, so a failure is no reason to stop.
      const { data } = await session.refetch();
      setCall({ details, history: data?.chat ?? [] });
    } catch {
      // `join.error` shows the reason. When the call cannot go on, the steps show what to do.
      setCall(null);
    }
  };

  const isOver = hasEnded || info.state === 'finished' || info.state === 'stopped';
  if (call && !hasEnded) {
    return (
      <RoomSection
        info={info}
        details={call.details}
        history={call.history}
        devices={devices ?? {}}
        isRejoining={join.isPending}
        onRejoin={() => void enter()}
        onEnded={() => {
          setHasEnded(true);
          onRefresh();
        }}
      />
    );
  }

  const step = info.consent.is_needed ? 0 : devices ? 2 : 1;
  return (
    <InterviewShell
      aside={
        <p className="font-bold">
          {info.job_title}, {info.company}
        </p>
      }
    >
      {isOver ? (
        <ResultScreen info={info} />
      ) : (
        <>
          <Steps steps={STEPS} current={step} />
          {step === 0 && <ConsentStep info={info} />}
          {step === 1 && (
            <ComputerStep
              needsCamera={info.recording_mode === 'video'}
              canSkip={info.state === 'running'}
              onDone={setDevices}
            />
          )}
          {step === 2 && (
            <WaitingStep
              info={info}
              clockOffsetMs={clockOffsetMs}
              isJoining={join.isPending}
              error={join.error?.message ?? null}
              onEnter={() => void enter()}
              onTimeReached={onRefresh}
            />
          )}
        </>
      )}
    </InterviewShell>
  );
}
