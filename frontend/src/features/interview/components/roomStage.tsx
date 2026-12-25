import type { AgentState } from '@livekit/components-react';

import { Initials } from '@/components/initials';
import { cn } from '@/lib/utils';

import { ROLE_LABELS } from '../format';
import type { InterviewInfo } from '../types';

const ACTIVITY: Partial<Record<AgentState, string>> = {
  speaking: 'Speaking',
  listening: 'Listening to you',
  thinking: 'Thinking',
};

type RoomStageProps = {
  interviewers: InterviewInfo['interviewers'];
  /** Null until an interviewer is in the room. */
  speakerName: string | null;
  activity: AgentState;
  isMicrophoneOn: boolean;
};

/** The three interviewers. The one who leads the conversation now is highlighted, with words and not only colour. */
export function RoomStage({ interviewers, speakerName, activity, isMicrophoneOn }: RoomStageProps) {
  return (
    <ul className="grid gap-4 sm:grid-cols-3">
      {interviewers.map(({ name, role }) => {
        const isActive = name === speakerName;
        const cannotHear = isActive && !isMicrophoneOn && activity === 'listening';
        const status = cannotHear ? 'Cannot hear you' : (isActive && ACTIVITY[activity]) || 'Listening';
        return (
          <li
            key={name}
            className={cn(
              'flex items-center gap-4 rounded-xl border p-5 sm:flex-col sm:py-8 sm:text-center',
              isActive ? 'border-primary bg-secondary' : 'bg-card',
            )}
          >
            <span className="relative">
              {isActive && activity === 'speaking' && (
                <span
                  aria-hidden
                  className="absolute inset-0 animate-sound-ring rounded-full bg-primary/20 motion-reduce:hidden"
                />
              )}
              <Initials className="relative size-14 text-xl sm:size-20 sm:text-2xl">{name[0]}</Initials>
            </span>
            <span className="min-w-0">
              <span className="block text-lg font-extrabold">{name}</span>
              <span className="block text-muted-foreground">{ROLE_LABELS[role]}, AI</span>
              <span className={cn('mt-1 block font-bold', cannotHear && 'text-destructive')}>
                {speakerName ? status : 'Joining…'}
              </span>
            </span>
          </li>
        );
      })}
    </ul>
  );
}
