'use client';

import { AudioLinesIcon, FlagIcon, HeadphonesIcon, MicOffIcon } from 'lucide-react';
import { useState, type ReactNode, type Ref } from 'react';

import { Panel } from '@/components/panel';
import { SplitLayout } from '@/components/splitLayout';
import { cn } from '@/lib/utils';

import { assignLooks } from '../discussion/looks';
import { STANCE_LABELS } from '../format';
import type { DiscussionInfo } from '../types';
import { DiscussionPerson } from './discussionPerson';
import { DiscussionScene } from './discussionScene';

type DiscussionLobbyProps = {
  discussion: DiscussionInfo;
  /** Of the whole call, with the discussion in it. */
  minutes: number;
  headingRef: Ref<HTMLHeadingElement>;
  /** Whether the room is open, and the buttons. */
  children: ReactNode;
};

/** Before the call: the topic, who is at the table and how it works. */
export function DiscussionLobby({ discussion, minutes, headingRef, children }: DiscussionLobbyProps) {
  const [canDraw3d, setCanDraw3d] = useState(true);
  const people = discussion.people.map(({ name, is_moderator }) => ({ name, isModerator: is_moderator }));
  const looks = assignLooks(people.map(({ name }) => name));
  const moderator = people.find(({ isModerator }) => isModerator)?.name ?? 'The moderator';
  // Decoration: two of them talk to each other.
  const [speaker, listener] = people.filter(({ isModerator }) => !isModerator);
  const interviewMinutes = minutes - discussion.minutes;

  return (
    <>
      <section
        className={cn(
          'relative flex flex-col gap-5 panel:justify-end panel:overflow-hidden panel:rounded-xl panel:bg-stage panel:p-6',
          canDraw3d && 'panel:min-h-120',
        )}
      >
        {canDraw3d && people.length > 0 && (
          <div className="relative h-82.5 overflow-hidden rounded-xl bg-stage panel:absolute panel:inset-0 panel:h-auto">
            <DiscussionScene
              topic={discussion.topic}
              people={people}
              looks={looks}
              view="table"
              placement="lobby"
              speakerName={speaker?.name ?? null}
              listenerName={listener?.name}
              onFail={() => setCanDraw3d(false)}
            />
          </div>
        )}
        <div
          data-avoid
          className="relative flex flex-col items-start gap-3.5 panel:w-125 panel:max-w-full panel:rounded-xl panel:bg-background panel:px-7 panel:py-6.5"
        >
          <p className="font-bold">{interviewMinutes > 0 ? 'First, a group discussion' : 'Group discussion'}</p>
          <h1 ref={headingRef} tabIndex={-1} className="text-3xl break-words outline-none">
            {discussion.topic}
          </h1>
          <p className="break-words whitespace-pre-wrap">{discussion.brief}</p>
          {discussion.candidate_stance && discussion.candidate_stance !== 'free' && (
            <p className="rounded-lg bg-sun-soft px-4 py-2.5 font-bold text-sun-foreground">
              {STANCE_LABELS[discussion.candidate_stance]}
            </p>
          )}
          {children}
        </div>
      </section>
      <SplitLayout className="panel:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)] panel:gap-8">
        <section className="flex min-w-0 flex-col gap-4">
          <h2>Who is at the table</h2>
          <p>Everyone else is AI. Only you are a person.</p>
          <ul className="grid grid-cols-[repeat(auto-fit,minmax(min(16.25rem,100%),1fr))] gap-3">
            {people.map(({ name, isModerator }) => (
              <li key={name} className="flex min-w-0 items-center gap-3.5 rounded-3xl bg-muted p-3">
                <DiscussionPerson look={looks.people[name]} className="size-16 shrink-0 rounded-full" />
                <div className="min-w-0">
                  <p className="font-bold break-words">{name}</p>
                  <p className="text-muted-foreground">{isModerator ? 'Moderator, AI' : 'AI'}</p>
                </div>
              </li>
            ))}
          </ul>
        </section>
        <TimePanel discussionMinutes={discussion.minutes} interviewMinutes={interviewMinutes} minutes={minutes} />
      </SplitLayout>
      <section className="flex flex-col gap-4">
        <h2>How it works</h2>
        <ul className="grid grid-cols-[repeat(auto-fit,minmax(min(15rem,100%),1fr))] gap-x-8 gap-y-5">
          {getRules(discussion, moderator).map(({ icon: Icon, title, text }) => (
            <li key={title} className="flex items-start gap-3.5">
              <span className="grid size-11 shrink-0 place-items-center rounded-full bg-secondary text-primary">
                <Icon aria-hidden className="size-5.5" />
              </span>
              <div className="min-w-0">
                <p className="font-bold">{title}</p>
                <p>{text}</p>
              </div>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}

type TimePanelProps = { discussionMinutes: number; interviewMinutes: number; minutes: number };

function TimePanel({ discussionMinutes, interviewMinutes, minutes }: TimePanelProps) {
  const hasInterview = interviewMinutes > 0;
  return (
    <Panel tone="sun">
      <h2>{hasInterview ? `${discussionMinutes} of your ${minutes} minutes` : `${discussionMinutes} minutes`}</h2>
      {hasInterview && (
        <>
          <div aria-hidden className="flex h-3 gap-1 *:rounded-full">
            <span className="bg-primary" style={{ flexGrow: discussionMinutes }} />
            <span className="bg-background" style={{ flexGrow: interviewMinutes }} />
          </div>
          <dl className="grid grid-cols-[1fr_auto] gap-x-4 gap-y-2">
            <dt>Group discussion</dt>
            <dd className="font-bold">{discussionMinutes} min</dd>
            <dt>Interview, right after</dt>
            <dd className="font-bold">{interviewMinutes} min</dd>
          </dl>
          <p>Same call. You do not join again.</p>
        </>
      )}
    </Panel>
  );
}

function getRules({ format, conclusion }: DiscussionInfo, moderator: string) {
  return [
    format === 'structured' && {
      icon: AudioLinesIcon,
      title: 'First, one after the other',
      text: 'Everyone says what they think. After that, you can speak at any time.',
    },
    format === 'free_flow' && {
      icon: AudioLinesIcon,
      title: 'Speak at any time',
      text: 'You do not have to wait. The others stop when you talk.',
    },
    conclusion === 'candidate_summarises' && {
      icon: FlagIcon,
      title: 'Sum up at the end',
      text: `${moderator} asks you for a short summary.`,
    },
    conclusion === 'moderator_summarises' && {
      icon: FlagIcon,
      title: 'The end',
      text: `${moderator} sums up what was said.`,
    },
    {
      icon: HeadphonesIcon,
      title: 'Use headphones',
      text: 'Then the others do not hear themselves.',
    },
    {
      icon: MicOffIcon,
      title: 'On mute',
      text: 'Only your browser listens, to remind you. Nothing is sent.',
    },
  ].filter((rule) => rule !== false);
}
