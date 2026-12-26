'use client';

import { useEffect, useEffectEvent, useRef, useState, type ReactNode } from 'react';

import { prefersReducedMotion } from '@/lib/motion/gsap';
import { cn } from '@/lib/utils';

import type { DiscussionScene as Scene, SceneState } from '../discussion/discuss3d';
import type { DiscussionLooks } from '../discussion/looks';
import type { DiscussionPerson } from '../types';
import { RoomVoiceBars } from './roomVoiceBars';

/** The candidate's place at the table. No name of a person looks like this. */
const YOU = ':you';
/** Narrower than this, the table moves up to make place for the cards. */
const NARROW = 700;

type SceneView = SceneState['view'];

type DiscussionSceneProps = {
  topic: string;
  people: DiscussionPerson[];
  looks: DiscussionLooks;
  view: SceneView;
  /** `lobby` leaves the left side free for a card, and sways slowly. */
  placement: 'room' | 'lobby';
  speakerName: string | null;
  /** Who the speaker looks at. */
  listenerName?: string | null;
  isInvited?: boolean;
  isTalking?: boolean;
  isMuted?: boolean;
  isPaused?: boolean;
  readVoiceLevel?: () => number;
  /** 3D does not work here. */
  onFail: () => void;
};

const getFraming = (placement: 'room' | 'lobby', view: SceneView, width: number) => {
  const isNarrow = width < NARROW;
  if (placement === 'lobby') return { shift: 0, shiftX: isNarrow ? 0 : -0.2 };
  if (!isNarrow) return { shift: -0.05, shiftX: 0.055 };
  return { shift: view === 'seat' ? -0.1 : -0.13, shiftX: 0.055 };
};

/** The table in 3D with a label over each person. Decoration for screen readers: put the people in text beside it. */
export function DiscussionScene(props: DiscussionSceneProps) {
  const { topic, people, looks, view, placement, speakerName, listenerName, isInvited, isTalking, isMuted } = props;
  const box = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLDivElement>(null);
  const scene = useRef<Scene | null>(null);
  const [isReady, setIsReady] = useState(false);

  const isMyTurn = Boolean(isTalking || (isInvited && !speakerName));
  const speaker = isMyTurn ? YOU : (speakerName ?? '');
  const to = !isMyTurn && isInvited ? YOU : (listenerName ?? '');
  const isPaused = props.isPaused ?? false;
  const state = isMyTurn && !isTalking ? 'asked' : 'speaking';

  const getState = useEffectEvent(
    (): SceneState => ({
      view,
      speaker,
      to,
      states: speaker ? { [speaker]: state } : {},
      paused: isPaused,
      ...getFraming(placement, view, box.current?.clientWidth ?? 0),
    }),
  );
  const getPeople = useEffectEvent(() => [
    { id: YOU, look: looks.candidate, name: 'You' },
    ...people.map(({ name, isModerator }) => ({
      id: name,
      look: looks.people[name],
      name,
      sub: isModerator ? 'Moderator' : undefined,
    })),
  ]);
  const fail = useEffectEvent(props.onFail);

  // Other people need another scene. Everything else changes in the one that is there.
  const cast = JSON.stringify([topic, people]);
  useEffect(() => {
    const element = canvas.current;
    const frame = box.current;
    if (!element || !frame) return;
    let isCurrent = true;
    const giveUp = () => {
      if (isCurrent) fail();
    };
    // It is large and needs a browser, so it loads only when a table is shown.
    import('../discussion/discuss3d.js')
      .then(() => {
        if (!isCurrent) return;
        scene.current =
          window.VerviqTable?.mount(element, {
            ...getState(),
            people: getPeople(),
            topic,
            still: prefersReducedMotion(),
            ...(placement === 'lobby' && { orbit: 1, dist: 6.7 }),
            labels: () => [...frame.querySelectorAll<HTMLElement>('[data-gd]')],
            avoid: () => [...(frame.closest('section')?.querySelectorAll<HTMLElement>('[data-avoid]') ?? [])],
            onReady: () => {
              if (isCurrent) setIsReady(true);
            },
            onFail: giveUp,
          }) ?? null;
        if (!scene.current) giveUp();
      })
      .catch(giveUp);
    const observer = new ResizeObserver(() => scene.current?.set(getState()));
    observer.observe(frame);
    return () => {
      isCurrent = false;
      observer.disconnect();
      scene.current?.dispose();
      scene.current = null;
      setIsReady(false);
    };
  }, [cast, topic, placement]);

  useEffect(() => {
    scene.current?.set(getState());
  }, [view, speaker, to, state, isPaused]);

  const readVoiceLevel = props.readVoiceLevel ?? (() => 0);
  return (
    <div
      ref={box}
      aria-hidden
      className={cn(
        'absolute inset-0 overflow-hidden transition-opacity duration-450 motion-reduce:transition-none',
        !isReady && 'opacity-0',
      )}
    >
      <div ref={canvas} className="absolute inset-0 cursor-grab active:cursor-grabbing" />
      {people.map(({ name, isModerator }) => {
        const isOn = name === speakerName;
        return (
          <SceneLabel key={name} id={name} tone={isOn ? 'on' : 'default'}>
            {isOn && <RoomVoiceBars isMoving={!isPaused} readLevel={readVoiceLevel} />}
            {name}
            <small className={cn('text-sm font-bold max-lg:hidden', !isOn && 'text-muted-foreground')}>
              {isModerator ? 'Moderator, AI' : 'AI'}
            </small>
          </SceneLabel>
        );
      })}
      <SceneLabel id={YOU} tone={isTalking ? 'on' : isMuted ? 'off' : 'default'}>
        You
      </SceneLabel>
    </div>
  );
}

type SceneLabelProps = { id: string; tone: 'default' | 'on' | 'off'; children: ReactNode };

/** The scene moves it: it writes `left`, `top` and `visibility`, so none of them is set here as a style. */
function SceneLabel({ id, tone, children }: SceneLabelProps) {
  return (
    <div
      data-gd={id}
      className={cn(
        'pointer-events-none absolute top-0 -left-100 inline-flex min-h-7 -translate-x-1/2 -translate-y-full items-center gap-1.5 rounded-full px-2.5 text-sm font-bold whitespace-nowrap transition-colors lg:min-h-9 lg:gap-2 lg:px-3.5 lg:text-base',
        tone === 'default' && 'bg-background text-foreground',
        tone === 'on' && 'bg-sun text-sun-foreground lg:min-h-10.5',
        tone === 'off' && 'bg-danger text-danger-foreground',
      )}
    >
      {children}
    </div>
  );
}
