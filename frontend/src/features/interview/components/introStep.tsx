'use client';

import {
  ArrowRightIcon,
  CaptionsIcon,
  CodeXmlIcon,
  MessageCircleIcon,
  ScaleIcon,
  ShieldCheckIcon,
  SmileIcon,
  UsersIcon,
} from 'lucide-react';

import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';

import { ROLE_LABELS } from '../format';
import type { InterviewInfo, StepPosition } from '../types';
import { InterviewerFace, InterviewersAtTable } from './interviewArt';
import type { LobbyListItem } from './lobbyList';
import { StepFooter } from './stepFooter';
import { HeroAccent, StepHero } from './stepHero';

const getPoints = (company: string, hasInterview: boolean): LobbyListItem[] => [
  ...(hasInterview
    ? [
        { icon: SmileIcon, text: 'The AI interviewers take turns. Only one speaks at a time.' },
        {
          icon: MessageCircleIcon,
          text: 'Answer out loud, as you would in a normal call. They can ask a follow-up, so the number of questions is not fixed.',
        },
      ]
    : [
        { icon: SmileIcon, text: 'Everyone at the table talks about one topic. You can speak at any time.' },
        { icon: MessageCircleIcon, text: 'Say what you think and why, and react to what the others say.' },
      ]),
  { icon: CaptionsIcon, text: 'Want to read along? Turn on captions at any time.' },
  { icon: CodeXmlIcon, text: 'For code or longer text, use the chat, or share your screen.' },
  {
    icon: ShieldCheckIcon,
    text: 'You can mute yourself at any time. If you leave the page, the call pauses and the hiring team sees a note.',
  },
  {
    icon: ScaleIcon,
    text: `Please answer in English. Your accent and how you sound are not scored. A person at ${company} makes the decision.`,
  },
];

type IntroStepProps = {
  info: InterviewInfo;
  position: StepPosition;
  /** Good light only matters then. */
  hasCamera: boolean;
  onDone: () => void;
};

/** What the interview is, who is there and how it works. */
export function IntroStep({ info, position, hasCamera, onDone }: IntroStepProps) {
  const { discussion } = info;
  // A group discussion is a call of its own, without interviewers.
  const hasInterview = info.interviewers.length > 0;
  return (
    <div className="flex flex-1 flex-col gap-8 duration-500 fade-in-0 slide-in-from-bottom-2 motion-safe:animate-in">
      <StepHero
        position={position}
        title={
          <>
            Hello {info.first_name}. Ready for your{' '}
            <HeroAccent>{hasInterview ? 'interview?' : 'discussion?'}</HeroAccent>
          </>
        }
        text={`It takes about ${info.minutes} minutes. Sit somewhere quiet${hasCamera ? ' with good light' : ''}, on a computer. A few short steps first, and the time only starts in the call.`}
        picture={<InterviewersAtTable className="mx-auto max-w-115 self-end" />}
      />
      <section className="flex flex-col gap-4">
        <div>
          <h2>Who you will meet</h2>
          <p>They are AI, not people.</p>
        </div>
        <ul className="grid grid-cols-[repeat(auto-fit,minmax(min(15rem,100%),1fr))] gap-4">
          {discussion && (
            <li className="flex min-w-0 items-center gap-3.5 rounded-xl bg-sun-soft p-4 text-sun-foreground">
              <span className="grid size-14 shrink-0 place-items-center rounded-full bg-sun">
                <UsersIcon aria-hidden className="size-7" />
              </span>
              <span className="min-w-0">
                <span className="block text-sm font-bold">
                  {hasInterview && 'First, '}
                  {discussion.minutes} minutes
                </span>
                <span className="block font-extrabold">Group discussion</span>
                <span className="block">With {discussion.people.length} AI people</span>
              </span>
            </li>
          )}
          {info.interviewers.map(({ name, role }) => (
            <li key={name} className="flex min-w-0 items-center gap-3.5 rounded-xl border p-4">
              <InterviewerFace role={role} />
              <span className="min-w-0">
                <span className="block font-extrabold break-words">{name}</span>
                <span className="block text-muted-foreground">{ROLE_LABELS[role]}</span>
              </span>
            </li>
          ))}
        </ul>
      </section>
      <Panel tone="muted">
        <h2>How it works</h2>
        <ul className="grid gap-x-8 gap-y-5 panel:grid-cols-2">
          {getPoints(info.company, hasInterview).map(({ icon: Icon, text }) => (
            <li key={text} className="flex items-start gap-3.5">
              <span className="grid size-11 shrink-0 place-items-center rounded-full bg-background text-primary">
                <Icon aria-hidden className="size-5.5" />
              </span>
              <span className="min-w-0 self-center">{text}</span>
            </li>
          ))}
        </ul>
      </Panel>
      <StepFooter title="Rules" text="What we save, and a few rules that keep things fair.">
        <Button type="button" size="lg" onClick={onDone}>
          Continue
          <ArrowRightIcon aria-hidden />
        </Button>
      </StepFooter>
    </div>
  );
}
