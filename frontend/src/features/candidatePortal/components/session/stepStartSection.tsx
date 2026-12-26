'use client';

import { LoaderCircleIcon } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { OptionCard } from '@/components/optionCard';
import { Panel } from '@/components/panel';
import { PublicPage } from '@/components/publicPage';
import { TextLink } from '@/components/textLink';
import { Button } from '@/components/ui/button';
import { closeFullScreen, openFullScreen } from '@/lib/hooks/useScreenLock';
import { stepLabels, stepWords, type StepKind } from '@/lib/roundKind';

import { useCandidatePage } from '../../api/hooks/useCandidatePage';
import { useStartStep } from '../../api/hooks/useStartStep';
import { useStepNotice } from '../../api/hooks/useStepNotice';
import { errorText } from '../../display';
import type { AttemptMode, StepNotice } from '../../types';
import { useCanListen } from '../../useSpeech';
import { NoticeText } from '../noticeText';
import { sessionProblem } from './sessionAccess';

/** What is checked and what to expect, before the clock starts. */
export function StepStartSection({ stepId }: { stepId: string }) {
  const page = useCandidatePage();
  const notice = useStepNotice(stepId);
  const round = page.data?.progress.find((step) => step.step_id === stepId);

  return (
    <PublicPage context={page.data?.organisation_name}>
      {sessionProblem(notice.error) ?? (
        <AsyncContent
          data={notice.data}
          error={notice.error}
          onRetry={() => void notice.refetch()}
          loadingLabel="Loading the step…"
        >
          {(data) => <GetReady notice={data} name={round?.name} minutes={round?.minutes} />}
        </AsyncContent>
      )}
    </PublicPage>
  );
}

const EXPECT: Record<StepKind, string[]> = {
  test: [
    'The clock starts when you press the button, and it does not stop.',
    'Your answers save by themselves. You can go back and change them until the time ends.',
    'If the time ends, we submit what you have written.',
  ],
  interview: [
    'You talk to AI interviewers, not to people. A person reads your answers and decides.',
    'Every question also shows as text. You can take your time to think.',
    'You can switch between speaking and typing at any moment. It does not change your score.',
    'If your connection is lost, come back within 10 minutes and you continue at the same question.',
  ],
  work_task: [
    'The clock starts when you press the button, and it does not stop.',
    'You read what is needed and hand in your result. You can change it until the time ends.',
    'Your work saves by itself. If the time ends, we submit what is saved.',
  ],
  group_discussion: ['You discuss a topic with AI people. No other candidate is there.'],
};

const FULL_SCREEN = [
  'Stay on this page. If you open another tab or window, you get one warning. The second time, your answers are submitted and you cannot come back.',
  'It runs in full screen only. If you leave it, or open another tab or window, the questions are hidden and we make a note. The clock keeps running.',
  'Close other programs and messages first. Copy, paste and the right-click menu do not work.',
];

/** What a task needs is known only after it has started. */
const WORK_TASK_RULES = [
  'If you can do everything on this page, such as writing code, it runs in full screen. If you open another tab or window, you get one warning. The second time, your work is submitted and you cannot come back.',
  'If the task has files for you, or asks for a file or a link, you can use other programs. Leaving the page is only noted.',
];

type GetReadyProps = {
  notice: StepNotice;
  /** The company's own name of the round. */
  name?: string;
  minutes?: number;
};

function GetReady({ notice, name, minutes }: GetReadyProps) {
  const router = useRouter();
  const canListen = useCanListen();
  const start = useStartStep(notice);
  const [hasRead, setHasRead] = useState(notice.accepted);
  const [chosenMode, setChosenMode] = useState<AttemptMode | null>(null);
  const [isRefused, setIsRefused] = useState(false);
  const isInterview = notice.kind === 'interview';
  const isWorkTask = notice.kind === 'work_task';
  const mode = !isInterview || !canListen ? 'text' : (chosenMode ?? 'voice');

  const begin = async () => {
    // Browsers open full screen only right after a click. The clock starts after that, never without full screen.
    const isOpen = await openFullScreen();
    // A task that needs other programs does not use it. The others ask again before they show anything.
    const canStart = isOpen || isWorkTask;
    setIsRefused(!canStart);
    if (!canStart) return;
    start.mutate(mode, {
      onSuccess: ({ id }) => router.replace(`/candidate/attempts/${id}`),
      onError: () => void closeFullScreen(),
    });
  };

  return (
    <>
      <div className="flex flex-col gap-2">
        <TextLink href="/candidate" className="self-start">
          Back to my application
        </TextLink>
        <h1>Get ready: {name || stepLabels[notice.kind]}</h1>
        <p className="text-lg">
          {stepLabels[notice.kind]}
          {minutes ? `, ${minutes} minutes` : ''}. Choose a quiet place with a steady internet connection.
        </p>
      </div>

      <Panel tone="mint" aria-labelledby="expect-title">
        <h2 id="expect-title">What to expect</h2>
        <ul className="list-disc space-y-1 pl-5">
          {[...EXPECT[notice.kind], ...(isWorkTask ? WORK_TASK_RULES : FULL_SCREEN)].map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      </Panel>

      <Panel>
        <NoticeText notice={notice.notice} />
        <OptionCard checked={hasRead} disabled={notice.accepted} onChange={(event) => setHasRead(event.target.checked)}>
          I have read what is checked, and I agree
        </OptionCard>
        <p className="text-muted-foreground">
          Do these checks not work for you? Go back and use &quot;Need a change?&quot; before you start.
        </p>
      </Panel>

      {isInterview && (
        <Panel aria-labelledby="mode-title">
          <h2 id="mode-title">How do you want to answer?</h2>
          <fieldset className="flex min-w-0 flex-col gap-3">
            <legend className="sr-only">How do you want to answer?</legend>
            <OptionCard
              type="radio"
              name="mode"
              checked={mode === 'voice'}
              disabled={!canListen}
              description={
                canListen
                  ? 'The questions are read aloud and you speak. Your browser turns your words into text. Some browsers send the sound to their own maker to do that.'
                  : 'This browser cannot turn speech into text. Use Chrome, Edge or Safari to speak.'
              }
              onChange={() => setChosenMode('voice')}
            >
              By voice
            </OptionCard>
            <OptionCard
              type="radio"
              name="mode"
              checked={mode === 'text'}
              description="You read the questions and type. No microphone is needed."
              onChange={() => setChosenMode('text')}
            >
              By text
            </OptionCard>
          </fieldset>
        </Panel>
      )}

      {isRefused && (
        <p role="alert" className="rounded-xl bg-danger p-4 text-danger-foreground">
          Your browser refused full screen. Allow it for this page, then start again. The clock has not started.
        </p>
      )}
      {start.error && (
        <p role="alert" className="rounded-xl bg-danger p-4 text-danger-foreground">
          {errorText(start.error)}
        </p>
      )}
      <Button
        type="button"
        size="lg"
        className="self-start max-sm:w-full"
        // Stays off after a success too, until the next page is there.
        disabled={!hasRead || start.isPending || start.isSuccess}
        aria-busy={start.isPending}
        onClick={() => void begin()}
      >
        {start.isPending && <LoaderCircleIcon aria-hidden className="animate-spin motion-reduce:animate-none" />}
        Start the {stepWords[notice.kind]}
      </Button>
    </>
  );
}
