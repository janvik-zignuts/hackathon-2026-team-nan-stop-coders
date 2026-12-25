'use client';

import { PauseIcon, PlayIcon } from 'lucide-react';
import { useRef, useState, type CSSProperties } from 'react';

import { Button } from '@/components/ui/button';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import { cn } from '@/lib/utils';

import { FIELDS, INTERVIEWERS, type InterviewerId } from '../content';
import { gsap, MOTION_OK, playInView, useGSAP } from '../motion';
import { FieldArt } from './fieldArt';
import { Interviewer } from './interviewer';

const FACE_BACKGROUND: Record<InterviewerId, string> = {
  anaya: 'fill-coral-soft',
  kabir: 'fill-secondary',
  ritu: 'fill-sun-soft',
};

/** Pick a field and an interviewer to see a question they would ask. */
export function AskPanel() {
  const [field, setField] = useState<(typeof FIELDS)[number]>(FIELDS[0]);
  const [speaker, setSpeaker] = useState<(typeof INTERVIEWERS)[number]>(INTERVIEWERS[1]);
  const [isPaused, setIsPaused] = useState(false);
  const questionRef = useRef<HTMLParagraphElement>(null);
  const artRef = useRef<HTMLDivElement>(null);
  const question = field.questions[speaker.id];

  useGSAP(
    () => {
      gsap.matchMedia().add(MOTION_OK, () => {
        gsap.from(questionRef.current, { opacity: 0, y: 14, duration: 0.45, ease: 'power3.out' });
      });
    },
    { dependencies: [question], revertOnUpdate: true },
  );

  useGSAP(
    () => {
      gsap.matchMedia().add(MOTION_OK, () => {
        playInView(artRef.current?.querySelectorAll('[data-motion]') ?? []);
      });
    },
    { dependencies: [field.id], revertOnUpdate: true },
  );

  const pauseLabel = isPaused ? 'Play the speaking animation' : 'Pause the speaking animation';

  return (
    <div className="flex flex-col gap-6">
      <div role="group" aria-label="Field" data-reveal className="flex flex-wrap gap-2">
        {FIELDS.map((item) => (
          <button
            key={item.id}
            type="button"
            aria-pressed={item.id === field.id}
            onClick={() => setField(item)}
            className="inline-flex min-h-11 items-center rounded-full border border-input bg-background px-4 leading-tight font-bold whitespace-nowrap transition-colors hover:bg-muted aria-pressed:border-primary aria-pressed:bg-primary aria-pressed:text-primary-foreground"
          >
            {item.name}
          </button>
        ))}
      </div>
      <div
        data-reveal
        className="grid items-center gap-5 rounded-xl bg-background p-5 lg:grid-cols-[minmax(0,1fr)_220px] lg:gap-10 lg:p-8"
      >
        <div className="flex min-w-0 flex-col gap-6">
          <div
            role="group"
            aria-label="Interviewer"
            className="grid grid-cols-3 gap-2 md:gap-3"
            style={{ '--voice-state': isPaused ? 'paused' : 'running' } as CSSProperties}
          >
            {INTERVIEWERS.map((person) => (
              <SpeakerButton
                key={person.id}
                person={person}
                isSpeaking={person.id === speaker.id}
                onPick={() => setSpeaker(person)}
              />
            ))}
          </div>
          <div className="flex items-start justify-between gap-3">
            <div aria-live="polite" className="flex min-h-23 min-w-0 flex-col gap-1">
              <p>{speaker.intro} asks</p>
              <p ref={questionRef} className="text-[1.625rem] leading-[1.3] font-extrabold">
                {question}
              </p>
            </div>
            {/* Nothing moves with reduced motion, so there is nothing to pause. */}
            <Tooltip>
              <TooltipTrigger
                render={
                  <Button
                    variant="outline"
                    size="icon"
                    aria-label={pauseLabel}
                    className="motion-reduce:hidden"
                    onClick={() => setIsPaused(!isPaused)}
                  />
                }
              >
                {isPaused ? <PlayIcon aria-hidden /> : <PauseIcon aria-hidden />}
              </TooltipTrigger>
              <TooltipContent>{pauseLabel}</TooltipContent>
            </Tooltip>
          </div>
        </div>
        <div ref={artRef} data-motion-own className="hidden lg:block">
          {/* The key gives each picture new elements, so no animation is left over from the last one. */}
          <FieldArt key={field.id} field={field.id} />
        </div>
      </div>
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
      className="flex min-w-0 flex-col items-center gap-2 rounded-xl bg-muted px-1 pt-3.5 pb-3 leading-snug transition-colors hover:bg-border aria-pressed:bg-primary aria-pressed:text-primary-foreground md:px-2 md:pt-5 md:pb-4"
    >
      <svg aria-hidden viewBox="0 0 120 120" className="size-16 rounded-full md:size-22">
        <rect width={120} height={120} className={FACE_BACKGROUND[person.id]} />
        <Interviewer id={person.id} isSpeaking={isSpeaking} />
      </svg>
      <strong>{person.name}</strong>
      <span className="text-sm">{person.role}</span>
      <VoiceBars isSpeaking={isSpeaking} />
    </button>
  );
}

const BAR_HEIGHTS = [14, 26, 34, 20, 30, 16];

function VoiceBars({ isSpeaking }: { isSpeaking: boolean }) {
  return (
    <span aria-hidden className="flex h-8.5 items-center gap-1.25">
      {BAR_HEIGHTS.map((height, index) => (
        <span
          key={height}
          className={cn('w-1.5 rounded-full', isSpeaking ? 'bg-sun motion-safe:animate-voice' : 'h-2 bg-input')}
          style={
            isSpeaking
              ? { height, animationDelay: `${index * -0.3}s`, animationPlayState: 'var(--voice-state)' }
              : undefined
          }
        />
      ))}
    </span>
  );
}
