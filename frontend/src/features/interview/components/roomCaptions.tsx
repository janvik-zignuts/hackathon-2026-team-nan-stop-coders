import type { ReactNode } from 'react';

import { cn } from '@/lib/utils';

import type { Caption } from '../types';
import { RoomFace } from './roomFace';
import { RoomLog } from './roomLog';

type RoomCaptionsProps = {
  captions: Caption[];
  /** The small picture of everyone but the candidate. */
  renderFace: (name: string) => ReactNode;
  firstName: string;
  isOpen: boolean;
};

/**
 * Not a live region: the voices already say it. It stays on the page while closed, so that its height can change
 * smoothly both ways and the room above makes place for it.
 */
export function RoomCaptions({ captions, renderFace, firstName, isOpen }: RoomCaptionsProps) {
  const last = captions.at(-1);
  return (
    <section
      aria-label="Captions"
      inert={!isOpen}
      className={cn(
        'grid shrink-0 transition-[grid-template-rows] duration-300 ease-in-out motion-reduce:transition-none',
        isOpen ? 'grid-rows-[1fr]' : 'grid-rows-[0fr]',
      )}
    >
      <div className="min-h-0 overflow-hidden bg-code pr-(--room-side) text-primary-foreground">
        <RoomLog
          data-glide
          aria-label="What was said"
          tail={`${last?.id} ${last?.text}`}
          // Opens at the newest line.
          mustFollow={!isOpen}
          className="mx-auto flex h-37 max-w-[calc(860px+3rem)] flex-col gap-3 overflow-y-auto px-5 py-3 -outline-offset-2 focus-visible:outline-primary-foreground lg:h-28 lg:px-6 short:h-20"
        >
          {captions.length === 0 && <li className="my-auto text-lg">Captions appear when someone speaks.</li>}
          {captions.map(({ id, isMine, name, text }) => (
            // `mt-auto` keeps the first lines at the bottom.
            <li key={id} className="flex gap-3.5 first:mt-auto">
              {isMine ? <RoomFace name={firstName} interviewers={[]} /> : renderFace(name)}
              <div className="min-w-0">
                <p className="text-sm leading-tight font-bold">{isMine ? 'You' : name}</p>
                <p className="text-lg leading-[1.4] break-words lg:text-xl lg:leading-[1.4]">{text}</p>
              </div>
            </li>
          ))}
        </RoomLog>
      </div>
    </section>
  );
}
