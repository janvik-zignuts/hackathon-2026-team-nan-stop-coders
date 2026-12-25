'use client';

import { KeyboardIcon, MicIcon, MicOffIcon, Volume2Icon } from 'lucide-react';
import Link from 'next/link';
import { useEffect, useEffectEvent, useId, useRef, useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { ConfirmDialog } from '@/components/confirmDialog';
import { Initials } from '@/components/initials';
import { LeaveNotice } from '@/components/leaveNotice';
import { Panel } from '@/components/panel';
import { ProgressBar } from '@/components/progressBar';
import { ScreenCover } from '@/components/screenCover';
import { SplitLayout } from '@/components/splitLayout';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { useLeaveLimit } from '@/lib/hooks/useLeaveLimit';
import { useScreenLock } from '@/lib/hooks/useScreenLock';
import { notify } from '@/lib/notify';
import { cn } from '@/lib/utils';

import { useAnswerTurn } from '../../api/hooks/useAnswerTurn';
import { useChangeMode } from '../../api/hooks/useChangeMode';
import { useContact } from '../../api/hooks/useContact';
import { useInterview } from '../../api/hooks/useInterview';
import { useReloadAttempt } from '../../api/hooks/useReloadAttempt';
import { useSendWarnings } from '../../api/hooks/useSendWarnings';
import { useSubmitAttempt } from '../../api/hooks/useSubmitAttempt';
import { errorText, interviewers } from '../../display';
import type { Attempt, AttemptMode, Interview, InterviewerRole } from '../../types';
import { useCameraChecks } from '../../useCameraChecks';
import { useScreenChecks } from '../../useScreenChecks';
import { clockOffset, clockText, useSecondsLeft } from '../../useServerClock';
import { useCanListen, useListener, useSpeaker } from '../../useSpeech';
import { ChecksPanel } from './checksPanel';

const MAX_TEXT = 10_000;
const ROLES: InterviewerRole[] = ['hr', 'domain', 'manager'];

export function InterviewRoom({ attempt }: { attempt: Attempt }) {
  const interview = useInterview(attempt.id);
  return (
    <AsyncContent
      data={interview.data}
      error={interview.error}
      onRetry={() => void interview.refetch()}
      loadingLabel="Opening the interview…"
    >
      {(data) => <Conversation attempt={attempt} interview={data} receivedAt={interview.dataUpdatedAt} />}
    </AsyncContent>
  );
}

type ConversationProps = { attempt: Attempt; interview: Interview; receivedAt: number };

function Conversation({ attempt, interview, receivedAt }: ConversationProps) {
  const id = useId();
  const canListen = useCanListen();
  const heading = useRef<HTMLHeadingElement>(null);
  const [current, setCurrent] = useState(interview.current);
  const [progress, setProgress] = useState(interview.progress);
  const [mode, setMode] = useState<AttemptMode>(interview.mode);
  const [draft, setDraft] = useState('');
  /** With the voice on: people can switch the microphone off and on. */
  const [isMuted, setIsMuted] = useState(false);
  const [asking, setAsking] = useState<'skip' | 'leave' | null>(null);

  const contact = useContact(attempt.id);
  const answer = useAnswerTurn(attempt.id);
  const changeMode = useChangeMode(attempt.id);
  const reload = useReloadAttempt(attempt.id);
  const warnings = useSendWarnings(attempt.id);
  const submit = useSubmitAttempt(attempt.id, () => warnings.flush());
  const speaker = useSpeaker();

  // The latest answer of the server: the deadline moves when time was lost with the connection.
  const reading = contact.data
    ? { serverNow: contact.data.server_now, deadlineAt: contact.data.deadline_at, receivedAt: contact.dataUpdatedAt }
    : { serverNow: interview.server_now, deadlineAt: interview.deadline_at, receivedAt };
  const seconds = useSecondsLeft(reading);
  const checks = {
    place: `Question ${progress.now}`,
    offsetMs: clockOffset(reading),
    onWarning: warnings.add.bind(warnings),
  };
  const { latest, finishAbsence } = useScreenChecks(checks);
  const camera = useCameraChecks({ ...checks, isEnabled: attempt.monitoring === 'screen_camera' });

  const isVoice = mode === 'voice' && canListen;
  const isBusy = answer.isPending || submit.isPending;
  const isListening = isVoice && !isMuted && !speaker.isSpeaking && !isBusy && !!current;
  const interim = useListener({
    isOn: isListening,
    onText: (text) =>
      text && setDraft((before) => `${before}${before && !/\s$/.test(before) ? ' ' : ''}${text}`.slice(0, MAX_TEXT)),
    onProblem: (message) => {
      setIsMuted(true);
      notify.warning(message);
    },
  });

  // Each new question is read aloud once.
  const question = current?.body;
  const questionId = current?.id;
  const readAloud = useEffectEvent(() => {
    if (question && isVoice) speaker.speak(question);
  });
  useEffect(() => {
    readAloud();
  }, [questionId]);

  // The step ended or stopped on the server: its state decides which screen comes next.
  const serverState = contact.data?.state;
  const isOver = serverState === 'submitted' || serverState === 'needs_team' || !current;
  const showWhatIsNext = useEffectEvent(async () => {
    speaker.stop();
    await warnings.flush();
    await reload();
  });
  useEffect(() => {
    if (isOver) void showWhatIsNext();
  }, [isOver]);

  const isRunning = !isOver && !submit.isPending;
  const lock = useScreenLock({ isOn: isRunning, isAsking: camera.state === 'starting' });

  const handIn = async () => {
    speaker.stop();
    const text = draft.trim();
    // What they wrote for this question counts too. When it cannot be sent, the earlier answers still do.
    if (current && text && !answer.isPending) {
      await answer.mutateAsync({ turnId: current.id, text }).catch(() => undefined);
    }
    submit.mutate(undefined, { onError: () => void reload() });
  };
  const {
    count: leaves,
    isOverLimit,
    warning,
  } = useLeaveLimit({
    id: attempt.id,
    isOn: isRunning,
    isAsking: camera.state === 'starting',
    onLimit: () => {
      finishAbsence();
      void handIn();
    },
  });

  const hasWarning = warning.isOpen && isRunning;

  if (!current) return <p role="status">Saving your interview…</p>;

  const send = (text: string) => {
    speaker.stop();
    answer.mutate(
      { turnId: current.id, text },
      {
        onSuccess: ({ next, progress: moved }) => {
          setAsking(null);
          setDraft('');
          setProgress(moved);
          setCurrent(next);
          heading.current?.focus();
        },
        onError: (error) => {
          setAsking(null);
          notify.danger(errorText(error));
          void contact.refetch();
        },
      },
    );
  };

  const switchMode = (next: AttemptMode) => {
    speaker.stop();
    changeMode.mutate(next, {
      onSuccess: (attemptNow) => {
        setMode(attemptNow.mode);
        setIsMuted(false);
      },
      onError: (error) => notify.danger(errorText(error)),
    });
  };

  const MicState = isListening ? MicIcon : MicOffIcon;
  const asker = interviewers[current.asked_by];

  return (
    <ScreenCover
      reason={lock}
      kind="interview"
      warning={{ ...warning, isOpen: hasWarning }}
      handIn={isOverLimit ? { isFailed: submit.isError, onRetry: () => void handIn() } : null}
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b pb-3">
        <p>
          Question {progress.now} of about {Math.max(progress.about, progress.now)}
        </p>
        <p className="text-lg">
          {seconds > 0 ? (
            <>
              <strong role="timer" className="tabular-nums">
                {clockText(seconds)}
              </strong>{' '}
              left
            </>
          ) : (
            'The time is over. Please finish this last question.'
          )}
        </p>
        <ProgressBar
          value={((progress.now - 1) / Math.max(1, progress.about)) * 100}
          label="Part of the interview that is done"
          className="basis-full"
        />
        <LeaveNotice count={leaves} kind="interview" />
      </div>

      {contact.isError && (
        <p role="alert" className="rounded-xl bg-danger p-4 text-danger-foreground">
          The connection is lost. We keep trying. Your answers so far are saved, and you have 10 minutes to come back.
        </p>
      )}

      <ul aria-label="Interviewers. They are AI, not people." className="grid gap-3 sm:grid-cols-3">
        {ROLES.map((role) => {
          const { name, role: title } = interviewers[role];
          const isAsking = role === current.asked_by;
          return (
            <li
              key={role}
              className={cn(
                'flex items-center gap-3 rounded-xl border bg-card p-3',
                isAsking && 'border-primary bg-secondary',
              )}
            >
              <Initials>{name[0]}</Initials>
              <span className="min-w-0 flex-1">
                <strong className="block">{name}</strong>
                {title}
              </span>
              {isAsking && <Badge variant="plain">{speaker.isSpeaking ? 'Speaking' : 'Listening'}</Badge>}
            </li>
          );
        })}
      </ul>

      <SplitLayout>
        <Panel>
          <p className="text-muted-foreground">
            {asker.name} asks
            {current.kind === 'follow_up' && ', about your last answer'}
            {current.kind === 'own_answer' && ', about your own answer in the test'}
          </p>
          <h1 ref={heading} tabIndex={-1} className="text-2xl wrap-break-word whitespace-pre-line outline-none">
            {current.body}
          </h1>
          {isVoice && (
            <Button
              type="button"
              variant="ghost"
              className="self-start"
              disabled={speaker.isSpeaking || isBusy}
              onClick={() => speaker.speak(current.body)}
            >
              <Volume2Icon aria-hidden />
              Hear it again
            </Button>
          )}

          <div className="flex flex-col gap-2 border-t pt-4">
            {isVoice && (
              <p role="status" className="flex items-center gap-2 font-bold">
                <MicState
                  aria-hidden
                  className={cn('size-5', isListening ? 'text-primary' : 'text-muted-foreground')}
                />
                {speaker.isSpeaking
                  ? 'The question is being read. The microphone waits.'
                  : isListening
                    ? 'We are listening. Speak in your own way.'
                    : 'The microphone is off.'}
              </p>
            )}
            <Label htmlFor={`${id}-answer`}>{isVoice ? 'Your words. You can correct them.' : 'Type your answer'}</Label>
            <Textarea
              id={`${id}-answer`}
              rows={8}
              maxLength={MAX_TEXT}
              disabled={isBusy}
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
            />
            {interim && <p className="text-muted-foreground italic">{interim}</p>}
          </div>

          <div className="flex flex-wrap gap-3">
            <Button
              type="button"
              className="max-sm:w-full"
              disabled={isBusy || !draft.trim()}
              aria-busy={answer.isPending}
              onClick={() => send(draft.trim())}
            >
              {answer.isPending ? 'Sending…' : 'Send answer'}
            </Button>
            {isVoice && (
              <Button
                type="button"
                variant="outline"
                className="max-sm:w-full"
                disabled={isBusy}
                onClick={() => {
                  // Speaking over the question means that the person is ready to answer.
                  speaker.stop();
                  setIsMuted(speaker.isSpeaking ? false : !isMuted);
                }}
              >
                {isListening ? <MicOffIcon aria-hidden /> : <MicIcon aria-hidden />}
                {isListening ? 'Mute' : 'Start speaking'}
              </Button>
            )}
            <Button
              type="button"
              variant="ghost"
              className="max-sm:w-full"
              disabled={isBusy}
              onClick={() => setAsking('skip')}
            >
              Skip this question
            </Button>
          </div>
        </Panel>

        <aside aria-label="Your interview" className="flex min-w-0 flex-col gap-4">
          <Panel tone="muted">
            <h2>How you answer</h2>
            <p>{isVoice ? 'By voice. You can type at any moment.' : 'By text.'} It does not change your score.</p>
            {isVoice ? (
              <Button
                type="button"
                variant="outline"
                disabled={changeMode.isPending}
                onClick={() => switchMode('text')}
              >
                <KeyboardIcon aria-hidden />
                Type instead
              </Button>
            ) : (
              canListen && (
                <Button
                  type="button"
                  variant="outline"
                  disabled={changeMode.isPending}
                  onClick={() => switchMode('voice')}
                >
                  <MicIcon aria-hidden />
                  Speak instead
                </Button>
              )
            )}
          </Panel>
          <ChecksPanel latest={latest} camera={camera.state} videoRef={camera.videoRef} />
          <Panel>
            <h2>Need to stop?</h2>
            <p>
              Your answers so far are saved. Come back within 10 minutes and you continue at the same question. After
              that, the company decides what happens.
            </p>
            <Button variant="outline" nativeButton={false} render={<Link href="/candidate" />}>
              Leave for a moment
            </Button>
            <Button type="button" variant="outline-destructive" disabled={isBusy} onClick={() => setAsking('leave')}>
              End the interview
            </Button>
          </Panel>
        </aside>
      </SplitLayout>

      <ConfirmDialog
        open={asking === 'skip' && !lock && !hasWarning && !isOverLimit}
        onOpenChange={(isOpen) => !isOpen && setAsking(null)}
        title="Skip this question?"
        description="What you wrote for it is not sent, and you cannot come back to it."
        confirmLabel="Skip"
        cancelLabel="Keep answering"
        isConfirming={answer.isPending}
        onConfirm={() => send('')}
      />
      <ConfirmDialog
        open={asking === 'leave' && !lock && !hasWarning && !isOverLimit}
        onOpenChange={(isOpen) => !isOpen && setAsking(null)}
        title="End the interview now?"
        description="The answers you sent are kept. The other questions stay without an answer, and you cannot come back."
        confirmLabel="End the interview"
        cancelLabel="Stay"
        isConfirming={submit.isPending}
        onConfirm={() =>
          submit.mutate(undefined, {
            onError: (error) => notify.danger(errorText(error)),
            onSettled: () => setAsking(null),
          })
        }
      />
    </ScreenCover>
  );
}
