import { MicOffIcon, PauseIcon, UnplugIcon } from 'lucide-react';
import type { ReactNode } from 'react';

import { Interviewer } from '@/components/interviewer';
import { cn } from '@/lib/utils';

import { FACES, ROLE_LABELS } from '../format';
import type { InterviewInfo, RoomViewProps } from '../types';
import { RoomVoiceBars } from './roomVoiceBars';

type PersonState = 'joining' | 'speaking' | 'listening' | 'thinking' | 'cannot_hear' | 'paused' | 'lost';

const STATES: Record<PersonState, { label: string; className: string }> = {
  joining: { label: 'Joining…', className: 'bg-secondary text-secondary-foreground' },
  speaking: { label: 'Speaking', className: 'bg-sun text-sun-foreground' },
  listening: { label: 'Listening', className: 'bg-primary text-primary-foreground' },
  thinking: { label: 'Thinking', className: 'bg-secondary text-secondary-foreground' },
  cannot_hear: { label: 'Cannot hear you', className: 'bg-coral-soft text-foreground' },
  paused: { label: 'Paused', className: 'bg-sun-soft text-sun-foreground' },
  lost: { label: 'Reconnecting', className: 'bg-danger text-danger-foreground' },
};

type RoomStageProps = Pick<RoomViewProps, 'phase' | 'leadName' | 'activity' | 'readVoiceLevel'> & {
  interviewers: InterviewInfo['interviewers'];
  isMicrophoneOn: boolean;
  /** Behind the chat of a phone. Nothing needs to follow the voice then. */
  isCovered: boolean;
};

function getState({ phase, activity, isMicrophoneOn }: RoomStageProps, isLead: boolean): PersonState {
  if (phase === 'connecting' || phase === 'waiting') return 'joining';
  if (phase === 'paused') return 'paused';
  // One connection carries all three voices, so they go together.
  if (phase === 'reconnecting' || phase === 'interviewer_lost') return 'lost';
  if (!isLead || activity === 'idle') return 'listening';
  return activity === 'listening' && !isMicrophoneOn && phase === 'live' ? 'cannot_hear' : activity;
}

/** The interviewers behind their table. The one who leads now sits forward, and every state has a word. */
export function RoomStage(props: RoomStageProps) {
  const people = props.interviewers.map((person) => {
    const isLead = person.name === props.leadName;
    return { ...person, isLead, state: getState(props, isLead) };
  });
  // Four or five names fit on a phone, but not their roles and the words for each state.
  const isCrowded = people.length > 3;
  const columns = { gridTemplateColumns: `repeat(${people.length}, minmax(0, 1fr))` };

  return (
    <section aria-label="Interviewers" className="flex flex-1 flex-col">
      <div
        aria-hidden
        className="relative min-h-50 flex-1 overflow-hidden short:min-h-28 @3xl:[@media(min-height:56rem)]:min-h-87.5"
      >
        <div className="absolute inset-0 mx-auto grid max-w-5xl grid-rows-1" style={columns}>
          {people.map(({ name, role, isLead, state }, index) => (
            <div key={name} data-glide className={cn('relative flex h-full min-w-0 items-end', isLead && 'z-10')}>
              <div
                className={cn(
                  'flex h-4/5 w-full origin-bottom justify-center transition-[scale,opacity] duration-500 ease-out motion-reduce:transition-none',
                  isLead ? 'scale-120' : 'scale-90',
                  state === 'lost' && 'opacity-35',
                  (state === 'paused' || state === 'joining') && 'opacity-60',
                )}
              >
                <div
                  className="h-full w-full motion-safe:animate-room-rise"
                  style={{ animationDelay: `${index * 0.12}s` }}
                >
                  <svg
                    viewBox="0 0 120 124"
                    preserveAspectRatio="xMidYMax meet"
                    className={cn(
                      'block size-full origin-bottom overflow-visible',
                      state === 'listening' && 'motion-safe:animate-breathe',
                    )}
                    style={{ animationDelay: `${index * -1.2}s` }}
                  >
                    {state === 'speaking' &&
                      [0, -1].map((delay) => (
                        <circle
                          key={delay}
                          cx={60}
                          cy={58}
                          r={36}
                          fill="none"
                          strokeWidth={2}
                          className="origin-center stroke-sun [transform-box:fill-box] motion-safe:animate-sound-ring motion-reduce:hidden"
                          style={{ animationDelay: `${delay}s` }}
                        />
                      ))}
                    <Interviewer id={FACES[role]} isSpeaking={state === 'speaking'} />
                  </svg>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* The front of the table. It goes on behind the chat, so nothing is uncovered while the chat slides. */}
      <div className="relative z-10 bg-primary-hover text-primary-foreground before:absolute before:inset-y-0 before:left-full before:w-(--room-side) before:bg-primary-hover">
        <ul
          className="mx-auto grid max-w-5xl gap-x-1 px-1 pt-1 pb-2 text-center @3xl:gap-x-3 @3xl:pb-3.5 short:py-0.5"
          style={columns}
        >
          {people.map(({ name, role, state }) => (
            <li
              key={name}
              data-glide
              className={cn(
                'flex min-w-0 flex-col items-center gap-0.5 rounded-lg px-1.5 py-1.5 transition-colors duration-250 motion-reduce:transition-none',
                state === 'speaking' && 'bg-primary',
              )}
            >
              <strong className="max-w-full leading-[1.3] break-words @3xl:text-xl">{name}</strong>
              <span className={cn('text-sm leading-tight @3xl:text-base', isCrowded && 'sr-only @3xl:not-sr-only')}>
                {ROLE_LABELS[role]}, AI
              </span>
              <span
                className={cn(
                  'mt-auto inline-flex min-h-7.5 items-center gap-1.5 rounded-full px-2.25 text-sm leading-tight font-bold transition-colors duration-250 @3xl:min-h-8.5 @3xl:gap-2.5 @3xl:px-3.5 @3xl:text-base',
                  STATES[state].className,
                )}
              >
                <span className={cn(!isCrowded && 'max-[24rem]:hidden')}>
                  <StateSign
                    state={state}
                    voice={<RoomVoiceBars isMoving={!props.isCovered} readLevel={props.readVoiceLevel} />}
                  />
                </span>
                <span className={cn(isCrowded && 'sr-only @3xl:not-sr-only')}>{STATES[state].label}</span>
              </span>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

const SIGN = 'size-4 motion-safe:animate-room-pop';
const still = () => 0;

/** Each state has its own shape, so that it does not depend on colour. */
function StateSign({ state, voice }: { state: PersonState; voice: ReactNode }) {
  if (state === 'speaking') return voice;
  if (state === 'listening') return <RoomVoiceBars isMoving={false} readLevel={still} />;
  if (state === 'cannot_hear') return <MicOffIcon aria-hidden className={SIGN} />;
  if (state === 'paused') return <PauseIcon aria-hidden className={SIGN} />;
  if (state === 'lost') return <UnplugIcon aria-hidden className={SIGN} />;
  return (
    <span aria-hidden className="flex items-center gap-1">
      {[0, 1, 2].map((index) => (
        <span
          key={index}
          className="size-1.5 rounded-full bg-current motion-safe:animate-dot"
          style={{ animationDelay: `${index * -0.2}s` }}
        />
      ))}
    </span>
  );
}
