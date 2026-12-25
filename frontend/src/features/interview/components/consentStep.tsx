'use client';

import {
  CaptionsIcon,
  CircleAlertIcon,
  CodeXmlIcon,
  MessageCircleIcon,
  ShieldCheckIcon,
  SmileIcon,
  UsersIcon,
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
import { ROLE_LABELS } from '../format';
import type { InterviewInfo, Notice, RecordingMode } from '../types';
import { useFocusOnMount } from '../useFocusOnMount';
import { InterviewerFace } from './interviewArt';
import { LobbyList, type LobbyListItem } from './lobbyList';

const getRules = (company: string): LobbyListItem[] => [
  { icon: SmileIcon, text: 'The AI interviewers take turns. Only one speaks at a time.' },
  {
    icon: MessageCircleIcon,
    text: 'Answer out loud, as you would in a normal call. They can ask a follow-up, so the number of questions is not fixed.',
  },
  { icon: CaptionsIcon, text: 'Want to read along? Turn on captions at any time.' },
  { icon: CodeXmlIcon, text: 'For code or longer text, use the chat, or share your screen.' },
  {
    icon: ShieldCheckIcon,
    text: 'You can mute yourself at any time. If you leave the page, the interview pauses and the hiring team sees a note.',
  },
  {
    icon: UsersIcon,
    text: `Please answer in English. Your accent and how you sound are not scored. A person at ${company} makes the decision.`,
  },
];

const AGREEMENTS: Record<RecordingMode, string> = {
  off: 'I agree to what is saved.',
  audio: 'I agree that my voice is recorded.',
  video: 'I agree that my camera, my voice and any screen I share are recorded.',
};

/** The backend sends no reason when only the notice of the campaign step changed. */
const isNoticeChanged = (error: Error | null) =>
  error instanceof ApiError && error.status === 409 && (!error.reason || error.reason === 'consent_changed');

export function ConsentStep({ info }: { info: InterviewInfo }) {
  const accept = useAcceptConsent();
  const [isAgreed, setIsAgreed] = useState(false);
  // Empty until they choose, so that nobody agrees by accident.
  const [checksAnswer, setChecksAnswer] = useState<'yes' | 'no' | null>(null);
  const headingRef = useFocusOnMount<HTMLHeadingElement>();
  const checkboxRef = useRef<HTMLInputElement>(null);
  const id = useId();
  const { consent } = info;
  const notices = [consent.notice, consent.data_notice, consent.monitoring_notice].filter((notice) => notice !== null);
  // Has its own answer, because it is a separate agreement.
  const checksNotice = consent.proctoring_notice ?? null;
  const isRefusalBlocked = checksNotice !== null && checksAnswer === 'no' && requiresCamera(info);
  const canSave = isAgreed && (checksNotice === null || checksAnswer !== null) && !isRefusalBlocked;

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
    <SplitLayout className="duration-500 fade-in-0 slide-in-from-bottom-2 motion-safe:animate-in panel:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)] panel:gap-8">
      <div className="flex min-w-0 flex-col gap-6">
        <div className="space-y-2">
          <h1 ref={headingRef} tabIndex={-1} className="wrap-anywhere outline-none">
            Hello {info.first_name}, read how it works
          </h1>
          <p className="text-lg">
            It takes about {info.minutes} minutes. Sit somewhere quiet
            {(info.recording_mode === 'video' || checksNotice) && ' with good light'}, on a computer.
          </p>
        </div>
        <div className="text-lg">
          <LobbyList items={getRules(info.company)} />
        </div>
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
          I understand that AI runs this interview. {AGREEMENTS[info.recording_mode]}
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
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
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
          </Button>
          {!canSave && !isRefusalBlocked && (
            <p id={`${id}-hint`} className="text-muted-foreground">
              {checksNotice
                ? 'Tick the box and answer the question about camera checks to continue.'
                : 'Tick the box to continue.'}
            </p>
          )}
        </div>
      </div>
      <Panel as="aside">
        <h2>Who you will meet</h2>
        <ul className="flex flex-col gap-3.5">
          {info.interviewers.map(({ name, role }) => (
            <li key={name} className="flex items-center gap-3">
              <InterviewerFace role={role} />
              <span className="min-w-0">
                <span className="block font-bold">{name}</span>
                <span className="text-muted-foreground">{ROLE_LABELS[role]}</span>
              </span>
            </li>
          ))}
        </ul>
        <p>They are AI, not people.</p>
      </Panel>
    </SplitLayout>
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
