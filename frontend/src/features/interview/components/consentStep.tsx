'use client';

import {
  AppWindowIcon,
  ArrowRightIcon,
  CameraIcon,
  CircleAlertIcon,
  MaximizeIcon,
  RotateCcwIcon,
  SmartphoneIcon,
  UserIcon,
} from 'lucide-react';
import { useId, useRef, useState } from 'react';

import { OptionCard } from '@/components/optionCard';
import { Panel } from '@/components/panel';
import { SplitLayout } from '@/components/splitLayout';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { ApiError } from '@/lib/api/errors';

import { useAcceptConsent } from '../api/hooks/useAcceptConsent';
import { requiresCamera } from '../cameraNeeds';
import { getCallWord } from '../format';
import type { InterviewInfo, Notice, RecordingMode, StepPosition } from '../types';
import { LobbyList, type LobbyListItem } from './lobbyList';
import { StepFooter } from './stepFooter';
import { HeroAccent, StepHero } from './stepHero';

const getRules = (hasCamera: boolean): LobbyListItem[] => [
  { icon: UserIcon, text: 'Be alone in a quiet room.' },
  ...(hasCamera ? [{ icon: CameraIcon, text: 'Keep your camera on and your face in the picture.' }] : []),
  { icon: SmartphoneIcon, text: 'Put your phone away, on silent.' },
  { icon: MaximizeIcon, text: 'Stay in full screen. If you leave it, the call is hidden until you are back.' },
  { icon: RotateCcwIcon, text: 'If your connection drops, open this page again. You go on where you stopped.' },
];

const AGREEMENTS: Record<RecordingMode, string> = {
  off: 'I agree to what is saved.',
  audio: 'I agree that my voice is recorded.',
  video: 'I agree that my camera, my voice and any screen I share are recorded.',
};

/** The backend sends no reason when only the notice of the campaign step changed. */
const isNoticeChanged = (error: Error | null) =>
  error instanceof ApiError && error.status === 409 && (!error.reason || error.reason === 'consent_changed');

type ConsentStepProps = {
  info: InterviewInfo;
  position: StepPosition;
  hasCamera: boolean;
  onBack: () => void;
};

/** The rules, what is saved, and the candidate's agreement to it. */
export function ConsentStep({ info, position, hasCamera, onBack }: ConsentStepProps) {
  const accept = useAcceptConsent();
  const [isAgreed, setIsAgreed] = useState(false);
  // Empty until they choose, so that nobody agrees by accident.
  const [checksAnswer, setChecksAnswer] = useState<'yes' | 'no' | null>(null);
  const checkboxRef = useRef<HTMLInputElement>(null);
  const id = useId();
  const { consent } = info;
  const notices = [consent.notice, consent.data_notice, consent.monitoring_notice].filter((notice) => notice !== null);
  // Has its own answer, because it is a separate agreement.
  const checksNotice = consent.proctoring_notice ?? null;
  const isRefusalBlocked = checksNotice !== null && checksAnswer === 'no' && requiresCamera(info);
  const canSave = isAgreed && (checksNotice === null || checksAnswer !== null) && !isRefusalBlocked;

  // A no to the checks leaves the camera on only for a video recording.
  const isPhotoNext = hasCamera && (checksAnswer !== 'no' || info.recording_mode === 'video');

  const save = () => {
    // The button keeps its focus while it is disabled, so a second press can still arrive here.
    if (!canSave || accept.isPending) return;
    accept.mutate(
      {
        version: consent.version,
        accepted: true,
        monitoring_version: consent.monitoring_notice?.version ?? null,
        accept_proctoring: checksNotice ? checksAnswer === 'yes' : null,
      },
      {
        // By now the new notice has loaded.
        onError: (error) => {
          if (!isNoticeChanged(error)) return;
          setIsAgreed(false);
          setChecksAnswer(null);
          checkboxRef.current?.focus();
        },
      },
    );
  };

  return (
    <div className="flex flex-1 flex-col gap-8 duration-500 fade-in-0 slide-in-from-bottom-2 motion-safe:animate-in">
      <StepHero
        position={position}
        title={
          <>
            A few <HeroAccent>rules</HeroAccent> that keep things fair
          </>
        }
        text="Read what we expect and what we save. Then tell us if you agree."
      />
      <SplitLayout className="panel:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)] panel:gap-8">
        <div className="flex min-w-0 flex-col gap-4">
          <h2>During the call</h2>
          <LobbyList items={getRules(hasCamera)} />
        </div>
        <Panel as="aside" tone="sun">
          <span className="grid size-11 place-items-center rounded-full bg-background">
            <AppWindowIcon aria-hidden className="size-5.5" />
          </span>
          <h2>You get one warning</h2>
          <p>
            Do not open another tab or window. The second time, the call ends and you cannot come back. Sharing your
            screen is fine.
          </p>
        </Panel>
      </SplitLayout>
      <div className="flex max-w-3xl min-w-0 flex-col gap-6">
        {notices.length > 1 && (
          <p className="font-bold">There are {notices.length} notices. Please read each one before you agree.</p>
        )}
        {notices.map((notice, index) => (
          <NoticePanel
            key={index}
            notice={notice}
            position={notices.length > 1 ? `Notice ${index + 1} of ${notices.length}` : null}
          />
        ))}
        {accept.error && (
          <Alert variant="destructive" id={`${id}-error`}>
            <CircleAlertIcon aria-hidden />
            <AlertDescription>
              {isNoticeChanged(accept.error)
                ? 'The notice changed. Please read it again, then answer again.'
                : accept.error.message}
            </AlertDescription>
          </Alert>
        )}
        <OptionCard
          ref={checkboxRef}
          checked={isAgreed}
          onChange={(event) => setIsAgreed(event.target.checked)}
          aria-describedby={accept.error ? `${id}-error` : undefined}
        >
          I understand that AI runs this {getCallWord(info)}. {AGREEMENTS[info.recording_mode]}
        </OptionCard>
        {checksNotice && (
          <>
            <NoticePanel notice={checksNotice} position={null} />
            <fieldset className="flex min-w-0 flex-col gap-3">
              <legend className="mb-3 font-bold">Do you agree to the camera checks?</legend>
              <OptionCard
                type="radio"
                name={`${id}-checks`}
                checked={checksAnswer === 'yes'}
                onChange={() => setChecksAnswer('yes')}
              >
                Yes, I agree to the camera checks
              </OptionCard>
              <OptionCard
                type="radio"
                name={`${id}-checks`}
                checked={checksAnswer === 'no'}
                onChange={() => setChecksAnswer('no')}
              >
                No, I do not agree
              </OptionCard>
            </fieldset>
            {isRefusalBlocked && (
              <p role="status">
                You need the camera checks to start this interview. If you cannot use a camera, contact {info.company}.
              </p>
            )}
          </>
        )}
      </div>
      <StepFooter
        title={isPhotoNext ? 'Photo' : 'Devices'}
        text={isPhotoNext ? 'See how you look on camera.' : 'Check your internet and microphone.'}
        onBack={onBack}
        isBackDisabled={accept.isPending}
        notice={
          !canSave &&
          !isRefusalBlocked && (
            <p id={`${id}-hint`} className="text-muted-foreground">
              {checksNotice
                ? 'Tick the box and answer the question about camera checks to continue.'
                : 'Tick the box to continue.'}
            </p>
          )
        }
      >
        <Button
          type="button"
          size="lg"
          focusableWhenDisabled
          disabled={!canSave || accept.isPending}
          aria-busy={accept.isPending}
          aria-describedby={canSave || isRefusalBlocked ? undefined : `${id}-hint`}
          onClick={save}
        >
          {accept.isPending ? 'Saving…' : 'Agree and continue'}
          {!accept.isPending && <ArrowRightIcon aria-hidden />}
        </Button>
      </StepFooter>
    </div>
  );
}

function NoticePanel({ notice, position }: { notice: Notice; position: string | null }) {
  return (
    <Panel tone="muted">
      <div>
        {position && <p className="text-sm font-bold text-muted-foreground">{position}</p>}
        <h2>{notice.title}</h2>
      </div>
      {notice.sections.map(({ heading, items }) => (
        <div key={heading} className="space-y-1.5">
          <h3 className="text-base">{heading}</h3>
          <ul className="list-disc space-y-1 pl-5">
            {items.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      ))}
    </Panel>
  );
}
