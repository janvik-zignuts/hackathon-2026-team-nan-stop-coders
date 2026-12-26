import { cn } from '@/lib/utils';

import type { DiscussionLooks } from '../discussion/looks';
import type { DiscussionPerson as Person } from '../types';
import { DiscussionPerson } from './discussionPerson';
import { RoomVoiceBars } from './roomVoiceBars';

type DiscussionGridProps = {
  people: Person[];
  looks: DiscussionLooks;
  speakerName: string | null;
  isPaused: boolean;
  readVoiceLevel: () => number;
};

/** The table in 2D, one tile for each person. The free sides belong to the cards of the stage. */
export function DiscussionGrid({ people, looks, speakerName, isPaused, readVoiceLevel }: DiscussionGridProps) {
  return (
    <ul
      data-lenis-prevent
      aria-label="At the table"
      className="absolute inset-0 grid auto-rows-[minmax(6.5rem,1fr)] grid-cols-[repeat(2,minmax(0,21.25rem))] justify-center gap-2 overflow-y-auto px-3 pt-37.5 pb-19 @3xl:justify-start @3xl:gap-4 @3xl:pt-5 @3xl:pr-58 @3xl:pb-28 @3xl:pl-6 @min-[85rem]:justify-center @min-[85rem]:px-6 @min-[85rem]:py-5"
    >
      {people.map(({ name, isModerator }) => {
        const isOn = name === speakerName;
        return (
          <li
            key={name}
            className={cn(
              'relative min-h-0 overflow-hidden rounded-xl border-5 transition-colors',
              isOn ? 'border-sun' : 'border-transparent',
            )}
          >
            <DiscussionPerson look={looks.people[name]} className="absolute inset-0" />
            <span
              className={cn(
                'absolute bottom-1.5 left-1.5 inline-flex min-h-7 max-w-[calc(100%-0.75rem)] items-center gap-2 rounded-full px-2.5 text-sm font-bold @3xl:bottom-3 @3xl:left-3 @3xl:min-h-8.5 @3xl:px-3 @3xl:text-base',
                isOn ? 'bg-sun text-sun-foreground' : 'bg-background text-foreground',
              )}
            >
              {isOn && <RoomVoiceBars isMoving={!isPaused} readLevel={readVoiceLevel} />}
              <span className="truncate">
                {name}, {isModerator && 'moderator, '}AI
              </span>
              {isOn && <span className="sr-only">, speaking</span>}
            </span>
          </li>
        );
      })}
    </ul>
  );
}
