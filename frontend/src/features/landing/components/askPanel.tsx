'use client';

import { useRef, useState } from 'react';

import { Interviewer, type InterviewerId } from '@/components/interviewer';
import { cn } from '@/lib/utils';

import { FIELDS, INTERVIEWERS } from '../content';
import { gsap, MOTION_OK, playInView, useGSAP } from '../motion';
import { AskSteps } from './askSteps';
import { FieldArt } from './fieldArt';

const FACE_BACKGROUND: Record<InterviewerId, string> = {
  anaya: 'fill-coral-soft',
  kabir: 'fill-secondary',
  ritu: 'fill-sun-soft',
};

/**
 * A live interview to watch: the interviewers take turns, and the visitor can pick a field and a person.
 * The turns wait while the pointer or the keyboard is in the room, and do not happen with reduced motion.
 */
export function AskPanel() {
  const [field, setField] = useState<(typeof FIELDS)[number]>(FIELDS[0]);
  const [speakerIndex, setSpeakerIndex] = useState(1);
  // Screen readers hear the question only after a choice, not on every automatic turn.
  const [isPicked, setIsPicked] = useState(false);
  const bubbleRef = useRef<HTMLDivElement>(null);
  const artRef = useRef<HTMLDivElement>(null);
  const speaker = INTERVIEWERS[speakerIndex] ?? INTERVIEWERS[0];
  const turn = `${field.id}-${speaker.id}`;

  useGSAP(
    () => {
      gsap.matchMedia().add(MOTION_OK, () => {
        const bubble = gsap.utils.selector(bubbleRef);
        gsap.from(bubble('[data-current] [data-word]'), {
          opacity: 0,
          y: 12,
          duration: 0.4,
          ease: 'power3.out',
          stagger: 0.05,
        });
        gsap.from(bubble('[data-current] [data-follow-up]'), {
          opacity: 0,
          y: 10,
          duration: 0.5,
          ease: 'power3.out',
          delay: 1.6,
        });
      });
    },
    { dependencies: [turn], revertOnUpdate: true },
  );

  useGSAP(
    () => {
      gsap.matchMedia().add(MOTION_OK, () => {
        gsap.from(artRef.current, { scale: 0.6, opacity: 0, duration: 0.5, ease: 'back.out(2)' });
        playInView(artRef.current?.querySelectorAll('[data-motion]') ?? []);
      });
    },
    { dependencies: [field.id], revertOnUpdate: true },
  );

  const pickSpeaker = (index: number) => {
    setIsPicked(true);
    setSpeakerIndex(index);
  };

  const handleTurnEnd = () => {
    setIsPicked(false);
    setSpeakerIndex((index) => (index + 1) % INTERVIEWERS.length);
  };

  return (
    <div className="flex flex-col gap-6">
      <div data-reveal className="group/room grid gap-3 lg:grid-cols-[13.5rem_minmax(0,1fr)] lg:gap-5">
        <div
          role="group"
          aria-label="Field"
          // One row to swipe on small screens, a list beside the room on large ones.
          className="-m-1 flex min-w-0 snap-x gap-2 overflow-x-auto p-1 lg:flex-col lg:overflow-visible"
        >
          {FIELDS.map((item) => (
            <button
              key={item.id}
              type="button"
              aria-pressed={item.id === field.id}
              onClick={() => {
                setIsPicked(true);
                setField(item);
              }}
              className="flex min-h-11 shrink-0 snap-start items-center rounded-full bg-background px-4 leading-tight font-bold whitespace-nowrap transition-colors duration-300 hover:bg-muted aria-pressed:bg-primary aria-pressed:text-primary-foreground lg:flex-1"
            >
              {item.name}
            </button>
          ))}
        </div>

        <div className="flex min-w-0 flex-col gap-5 rounded-xl bg-primary p-3 text-primary-foreground md:p-6">
          <div role="group" aria-label="Interviewer" className="grid grid-cols-3 gap-2 md:gap-4">
            {INTERVIEWERS.map((person, index) => (
              <SpeakerButton
                key={person.id}
                person={person}
                isSpeaking={index === speakerIndex}
                onPick={() => pickSpeaker(index)}
              />
            ))}
          </div>

          <div className="relative">
            {/* The tail of the bubble slides to the speaker. */}
            <span
              aria-hidden
              className="absolute -top-2 left-0 flex w-1/3 justify-center transition-transform duration-500 ease-out motion-reduce:transition-none"
              style={{ transform: `translateX(${speakerIndex * 100}%)` }}
            >
              <span className="size-4 rotate-45 rounded-[3px] bg-background" />
            </span>
            <div className="grid items-center gap-4 rounded-xl bg-background p-5 text-foreground md:grid-cols-[minmax(0,1fr)_8rem] md:p-6">
              <div ref={bubbleRef} aria-live={isPicked ? 'polite' : 'off'} className="grid">
                {/* All three lie on top of each other, so the longest sets the height and the page never jumps. */}
                {INTERVIEWERS.map((person, index) => (
                  <div
                    key={person.id}
                    data-current={index === speakerIndex || undefined}
                    className={cn('col-start-1 row-start-1 flex flex-col gap-2', index !== speakerIndex && 'invisible')}
                  >
                    <p className="text-muted-foreground">{person.intro} asks</p>
                    <p className="text-xl leading-[1.3] font-extrabold md:text-[1.625rem]">
                      {field.questions[person.id].split(' ').map((word, position) => (
                        <span key={`${position}-${word}`}>
                          <span data-word className="inline-block">
                            {word}
                          </span>{' '}
                        </span>
                      ))}
                    </p>
                    <p data-follow-up className="rounded-lg bg-muted px-3.5 py-2.5">
                      <strong>Then, for example:</strong> {field.followUps[person.id]}
                    </p>
                  </div>
                ))}
              </div>
              <div ref={artRef} data-motion-own className="hidden justify-self-center md:block">
                <div className="motion-safe:animate-float">
                  {/* The key gives each picture new elements, so no animation is left over from the last one. */}
                  <FieldArt key={field.id} field={field.id} className="size-32" />
                </div>
              </div>
            </div>
          </div>

          {/* The time left in this turn. When it ends, the next interviewer speaks. */}
          <div aria-hidden className="h-1.5 overflow-hidden rounded-full bg-primary-hover motion-reduce:hidden">
            <div
              key={turn}
              onAnimationEnd={handleTurnEnd}
              className="h-full origin-left rounded-full bg-sun group-hover/room:[animation-play-state:paused] group-has-focus-visible/room:[animation-play-state:paused] motion-safe:animate-turn-timer"
            />
          </div>
        </div>
      </div>

      <AskSteps />
    </div>
  );
}

type SpeakerButtonProps = { person: (typeof INTERVIEWERS)[number]; isSpeaking: boolean; onPick: () => void };

function SpeakerButton({ person, isSpeaking, onPick }: SpeakerButtonProps) {
  return (
    <button
      type="button"
      aria-pressed={isSpeaking}
      onClick={onPick}
      className="flex min-w-0 flex-col items-center gap-2 rounded-xl border-2 border-transparent bg-primary-hover px-1 py-4 leading-snug transition-[border-color,translate] duration-500 hover:border-secondary focus-visible:outline-primary-foreground aria-pressed:-translate-y-1 aria-pressed:border-sun motion-reduce:transition-none md:px-2 md:py-5"
    >
      <span
        className={cn(
          'relative transition-[scale] duration-500 motion-reduce:transition-none',
          isSpeaking ? 'scale-110' : 'scale-90',
        )}
      >
        {isSpeaking &&
          [0, -1].map((delay) => (
            <span
              key={delay}
              aria-hidden
              className="absolute inset-0 rounded-full border-2 border-sun motion-safe:animate-sound-ring motion-reduce:hidden"
              style={{ animationDelay: `${delay}s` }}
            />
          ))}
        <svg
          aria-hidden
          viewBox="0 0 120 120"
          className={cn('relative block size-16 rounded-full md:size-24', !isSpeaking && 'motion-safe:animate-breathe')}
        >
          <rect width={120} height={120} className={FACE_BACKGROUND[person.id]} />
          <Interviewer id={person.id} isSpeaking={isSpeaking} />
        </svg>
      </span>
      <strong>{person.name}</strong>
      <span className="text-sm">{person.role}</span>
      <VoiceBars isSpeaking={isSpeaking} />
    </button>
  );
}

const BAR_HEIGHTS = [14, 26, 34, 20, 30, 16];

/** A voice wave for the speaker, and listening dots for the others. */
function VoiceBars({ isSpeaking }: { isSpeaking: boolean }) {
  return (
    <span aria-hidden className="flex h-8.5 items-center gap-1.25">
      {isSpeaking
        ? BAR_HEIGHTS.map((height, index) => (
            <span
              key={height}
              className="w-1.5 rounded-full bg-sun motion-safe:animate-voice"
              style={{ height, animationDelay: `${index * -0.3}s` }}
            />
          ))
        : [0, 1, 2].map((index) => (
            <span
              key={index}
              className="size-2 rounded-full bg-secondary motion-safe:animate-dot"
              style={{ animationDelay: `${index * -0.2}s` }}
            />
          ))}
    </span>
  );
}
