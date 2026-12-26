'use client';

import { LoaderCircleIcon, TriangleAlertIcon } from 'lucide-react';
import dynamic from 'next/dynamic';
import { useEffect, useState } from 'react';

import { Steps } from '@/components/steps';
import { Button } from '@/components/ui/button';
import { ApiError } from '@/lib/api/errors';
import { closeFullScreen, openFullScreen } from '@/lib/hooks/useScreenLock';

import { useInterview } from '../api/hooks/useInterview';
import { useInterviewSession } from '../api/hooks/useInterviewSession';
import { useJoinInterview } from '../api/hooks/useJoinInterview';
import { requiresCamera, usesCamera } from '../cameraNeeds';
import { getCallWord } from '../format';
import { createMediaStore } from '../media/mediaStore';
import { useMedia } from '../media/useMedia';
import { isFinalRefusal } from '../refusals';
import type { InterviewInfo, JoinDetails, SavedChatMessage } from '../types';
import { ComputerStep } from './computerStep';
import { ConsentStep } from './consentStep';
import { InterviewShell } from './interviewShell';
import { IntroStep } from './introStep';
import { JoinForm } from './joinForm';
import { MessageScreen } from './messageScreen';
import { PhotoStep } from './photoStep';
import { RefusalScreen } from './refusalScreen';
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

const STEP_NAMES = {
  intro: 'Welcome',
  rules: 'Rules',
  photo: 'Photo',
  devices: 'Devices',
  start: 'Start',
} as const;
type StepId = keyof typeof STEP_NAMES;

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

// Lockdown Mode of an iPhone and some company rules turn calls off. Joining would start the interview and use a credit.
const canCall = () => typeof RTCPeerConnection !== 'undefined';

/** No answer from the server, or it is busy. Trying again can help, so the room stays. */
const isPassing = (error: unknown) =>
  !(error instanceof ApiError) || error.status === 0 || error.status === 429 || error.status >= 500;

function InterviewFlow({ info, clockOffsetMs, onRefresh }: InterviewFlowProps) {
  const join = useJoinInterview();
  const session = useInterviewSession();
  // Owned here, above the test and the room, so the browser asks for the microphone once.
  const [media] = useState(createMediaStore);
  const { camera } = useMedia(media);
  const [hasSeenIntro, setHasSeenIntro] = useState(false);
  const [isPhotoDone, setIsPhotoDone] = useState(false);
  const [isTested, setIsTested] = useState(false);
  const [call, setCall] = useState<Call | null>(null);
  const [hasEnded, setHasEnded] = useState(false);
  const [isRefused, setIsRefused] = useState(false);
  const needsCamera = usesCamera(info);
  const isCameraRequired = needsCamera && requiresCamera(info);

  // Also when the page is hidden by a client-side navigation: nobody is recorded without seeing it.
  useEffect(() => () => media.close(), [media]);

  const enter = async () => {
    if (join.isPending) return;
    try {
      const details = await join.mutateAsync();
      // The chat so far. Without it the call still works, so a failure is no reason to stop.
      const { data } = await session.refetch();
      setCall({ details, history: data?.chat ?? [] });
    } catch (error) {
      // `join.error` shows the reason. When the call cannot go on, the steps show what to do.
      if (call && isPassing(error)) return;
      setCall(null);
      void closeFullScreen();
    }
  };

  /** Call it from a click: browsers open full screen only then. In the room, the cover asks for it again. */
  const enterFullScreen = async () => {
    const isOpen = await openFullScreen();
    setIsRefused(!isOpen);
    if (isOpen) await enter();
  };

  const end = () => {
    media.close();
    void closeFullScreen();
    setHasEnded(true);
    onRefresh();
  };

  const isOver = hasEnded || info.state === 'finished' || info.state === 'stopped';
  if (call && !hasEnded) {
    return (
      <RoomSection
        info={info}
        details={call.details}
        media={media}
        history={call.history}
        isRejoining={join.isPending}
        rejoinError={join.error?.message ?? null}
        onRejoin={() => void enter()}
        onEnded={end}
      />
    );
  }

  const refusal = join.error instanceof ApiError ? join.error : null;
  // Back to the test when a required camera stops before they enter.
  const isReady = isTested && (!isCameraRequired || camera.status === 'on');
  // The server only says for sure after the agreement. Until then, the notice about camera checks tells it.
  const hasCamera = needsCamera || Boolean(info.consent.is_needed && info.consent.proctoring_notice);
  // Whoever was already in the call wants to go back, not to take a photo.
  const hasPhotoStep = hasCamera && info.state !== 'running';
  const steps: StepId[] = ['intro', 'rules', ...(hasPhotoStep ? ['photo' as const] : []), 'devices', 'start'];
  const getStep = (): StepId => {
    if (info.consent.is_needed) return hasSeenIntro ? 'rules' : 'intro';
    if (hasPhotoStep && !isPhotoDone) return 'photo';
    return isReady ? 'start' : 'devices';
  };
  const step = getStep();
  const index = steps.indexOf(step);
  const position = { number: index + 1, total: steps.length, name: STEP_NAMES[step] };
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
      ) : refusal && isFinalRefusal(refusal) ? (
        <RefusalScreen
          refusal={refusal}
          call={getCallWord(info)}
          company={info.company}
          onRetry={() => {
            join.reset();
            onRefresh();
          }}
        />
      ) : (
        <>
          {/* On a phone, the opening of each step says where they are. */}
          <Steps
            steps={steps.map((id) => STEP_NAMES[id])}
            current={index}
            className="grid-cols-[repeat(auto-fit,minmax(8.5rem,1fr))] max-panel:hidden"
          />
          {step === 'intro' && (
            <IntroStep info={info} position={position} hasCamera={hasCamera} onDone={() => setHasSeenIntro(true)} />
          )}
          {step === 'rules' && (
            <ConsentStep info={info} position={position} hasCamera={hasCamera} onBack={() => setHasSeenIntro(false)} />
          )}
          {step === 'photo' && <PhotoStep media={media} position={position} onDone={() => setIsPhotoDone(true)} />}
          {step === 'devices' && (
            <ComputerStep
              media={media}
              position={position}
              needsCamera={needsCamera}
              isCameraRequired={isCameraRequired}
              isCameraRecorded={info.recording_mode === 'video'}
              canSkip={info.state === 'running'}
              // The agreement is saved, so there is no way back to it.
              onBack={hasPhotoStep ? () => setIsPhotoDone(false) : undefined}
              onDone={() => setIsTested(true)}
            />
          )}
          {step === 'start' && !canCall() && (
            <MessageScreen
              role="alert"
              icon={<TriangleAlertIcon />}
              title="This browser cannot make calls"
              text="Your call has not started. Turn off Lockdown Mode for this website, or open the same link in Chrome, Edge or Safari on another device."
            />
          )}
          {step === 'start' && canCall() && (
            <WaitingStep
              info={info}
              position={position}
              clockOffsetMs={clockOffsetMs}
              isJoining={join.isPending}
              refusal={refusal}
              isFullScreenRefused={isRefused}
              onEnter={() => {
                // Does nothing for what is on. After a visit to another page they are off, and Safari needs a click.
                void media.open({ camera: needsCamera });
                void enterFullScreen();
              }}
              onTestAgain={() => setIsTested(false)}
              onTimeReached={onRefresh}
            />
          )}
        </>
      )}
    </InterviewShell>
  );
}
