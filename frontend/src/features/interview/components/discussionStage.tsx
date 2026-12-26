'use client';

import { MicOffIcon, VideoOffIcon } from 'lucide-react';
import type { ReactNode } from 'react';

import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

import type { DiscussionLooks } from '../discussion/looks';
import type { DiscussionViewProps } from '../types';
import { DiscussionGrid } from './discussionGrid';
import { DiscussionScene } from './discussionScene';
import { RoomVoiceBars } from './roomVoiceBars';
import { TrackVideo } from './trackVideo';

type DiscussionStageProps = DiscussionViewProps & {
  looks: DiscussionLooks;
  is3d: boolean;
  view: 'table' | 'seat';
  onFail: () => void;
  /** The choices of the view, for screens where the bar below has no place for them. */
  children: ReactNode;
};

/** The table with everyone, what happens now, and the candidate's own picture. It fills its box and never scrolls. */
export function DiscussionStage(props: DiscussionStageProps) {
  const { discussion, looks, phase, microphone, readVoiceLevel, children } = props;
  const { topic, people, speakerName, isTalking, invitedBy, muteHint } = discussion;
  const isPaused = phase === 'paused';
  const isAsked = invitedBy !== null && !isTalking;
  return (
    <section
      aria-label="Discussion table"
      className="@container absolute inset-y-0 right-(--room-side) left-0 text-primary-foreground"
    >
      {/* The people arrive with the first message when the page did not know them. */}
      {people.length > 0 &&
        (props.is3d ? (
          <>
            <DiscussionScene
              topic={topic}
              people={people}
              looks={looks}
              view={props.view}
              placement="room"
              speakerName={speakerName}
              isInvited={isAsked}
              isTalking={isTalking}
              isMuted={!microphone.isOn}
              isPaused={isPaused}
              readVoiceLevel={readVoiceLevel}
              onFail={props.onFail}
            />
            <ul aria-label="At the table" className="sr-only">
              {people.map(({ name, isModerator }) => (
                <li key={name}>
                  {name}, {isModerator && 'moderator, '}AI{name === speakerName && ', speaking'}
                </li>
              ))}
            </ul>
          </>
        ) : (
          <DiscussionGrid
            people={people}
            looks={looks}
            speakerName={speakerName}
            isPaused={isPaused}
            readVoiceLevel={readVoiceLevel}
          />
        ))}
      <SayCard {...props} isAsked={isAsked} />
      <OwnTile {...props} isAsked={isAsked} />
      {muteHint && (
        <div
          role="alert"
          data-avoid
          className="absolute right-3 bottom-19 left-3 z-30 flex items-center justify-between gap-4 rounded-xl bg-destructive p-3 pl-4.5 font-bold text-destructive-foreground motion-safe:animate-room-pop @3xl:right-auto @3xl:bottom-28 @3xl:left-1/2 @3xl:-translate-x-1/2 @3xl:text-lg @min-[73rem]:bottom-5"
        >
          <MicOffIcon aria-hidden className="size-6 shrink-0" />
          <span className="min-w-0 @3xl:whitespace-nowrap">
            {muteHint === 'talking' ? 'You are talking, but your mic is off' : 'You are on mute'}
          </span>
          <Button
            type="button"
            variant="outline"
            className="border-transparent text-destructive hover:text-destructive focus-visible:outline-destructive-foreground"
            disabled={microphone.isBusy}
            focusableWhenDisabled
            onClick={microphone.onToggle}
          >
            Unmute
          </Button>
        </div>
      )}
      <div data-avoid className="absolute bottom-3 left-3 z-20 flex flex-wrap gap-2 lg:hidden">
        {children}
      </div>
    </section>
  );
}

type PartProps = DiscussionViewProps & { isAsked: boolean };

function getLines({ info, discussion, phase, microphone, isAsked }: PartProps): [string, string] {
  if (phase === 'connecting') return ['Connecting…', 'We are getting the discussion ready'];
  if (phase === 'waiting') return ['The others are joining…', 'This takes a few seconds'];
  if (phase === 'reconnecting') return ['We are connecting you again…', 'Your connection dropped'];
  if (phase === 'interviewer_lost')
    return ['One moment, please stay here', 'The others lost the connection. They come back within about a minute'];
  if (phase === 'ending' || discussion.isLast) return ['The discussion is over', 'We are saving what you said'];

  const { speakerName: speaker, invitedBy, people, isTalking } = discussion;
  const isLastWords = discussion.phase === 'conclusion';
  if (isTalking) return ['We can hear you', isLastWords ? 'Sum up in a few sentences' : 'The others are listening'];
  if (isAsked && speaker !== null) return [`${invitedBy ?? speaker} is asking you`, 'Get ready to answer'];
  if (isAsked)
    return microphone.isOn
      ? [`Your turn, ${info.first_name}`, 'Speak when you are ready']
      : [`It is your turn, ${info.first_name}`, 'Turn your microphone on so we can hear you'];
  if (speaker !== null) {
    const isModerator = people.some(({ name, isModerator }) => isModerator && name === speaker);
    return [`${speaker} is speaking`, isModerator ? 'Moderator' : 'You can speak at any time'];
  }
  return ['The floor is open', 'You can speak at any time'];
}

function SayCard(props: PartProps) {
  const { isAsked, phase } = props;
  const [title, detail] = getLines(props);
  return (
    <div
      data-avoid
      className={cn(
        'absolute top-3 left-3 z-10 max-w-[calc(100%-8rem)] rounded-[20px] px-4 pt-2.5 pb-3 transition-colors @3xl:top-auto @3xl:bottom-5 @3xl:left-5 @3xl:max-w-75 @3xl:rounded-3xl @3xl:px-5.5 @3xl:pt-3 @3xl:pb-3.5',
        isAsked && phase === 'live' ? 'bg-sun text-sun-foreground' : 'bg-background text-foreground',
      )}
    >
      <h2 className="text-[1.1875rem] break-words @3xl:text-[1.375rem]">{title}</h2>
      <p className="leading-snug">{detail}</p>
    </div>
  );
}

function OwnTile({ camera, microphone, discussion, phase, readOwnLevel, isAsked }: PartProps) {
  const track = camera?.isOn ? camera.track : null;
  const isLit = phase === 'live' && (isAsked || discussion.isTalking);
  return (
    <div data-avoid className="absolute top-3 right-3 z-20 w-24 @3xl:top-5 @3xl:right-5 @3xl:w-50">
      {camera && (
        <div
          className={cn(
            'aspect-square overflow-hidden rounded-lg border-4 bg-secondary text-secondary-foreground transition-colors @3xl:aspect-16/10 @3xl:rounded-[20px]',
            isLit ? 'border-sun' : 'border-background',
          )}
        >
          {track ? (
            <TrackVideo track={track} aria-label="Your camera" className="size-full -scale-x-100 object-cover" />
          ) : (
            <span className="grid size-full place-items-center">
              <VideoOffIcon aria-hidden className="size-7 @3xl:size-9" />
              <span className="sr-only">Your camera is off</span>
            </span>
          )}
        </div>
      )}
      <p
        className={cn(
          'mt-1.5 flex min-h-7.5 items-center justify-between gap-2 rounded-full px-2.5 text-sm font-bold @3xl:mt-2 @3xl:min-h-9 @3xl:px-3.5 @3xl:text-base',
          microphone.isOn ? 'bg-background text-foreground' : 'bg-danger text-danger-foreground',
        )}
      >
        You
        {microphone.isOn ? (
          <RoomVoiceBars isMoving={phase === 'live'} readLevel={readOwnLevel} />
        ) : (
          <>
            <MicOffIcon aria-hidden className="size-5" />
            <span className="sr-only">Microphone off</span>
          </>
        )}
      </p>
    </div>
  );
}
