import { CaptionsIcon } from 'lucide-react';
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
          className="mx-auto flex h-37 max-w-[calc(860px+3rem)] scrollbar-slim flex-col gap-3 overflow-y-auto px-5 py-3 -outline-offset-2 focus-visible:outline-primary-foreground lg:h-32 lg:px-6 short:h-20 short:py-2 [&::-webkit-scrollbar-thumb]:bg-code-line [&::-webkit-scrollbar-thumb:hover]:bg-primary-foreground"
        >
          {captions.length === 0 && (
            <li className="my-auto flex items-center gap-3 text-lg text-code-comment lg:justify-center">
              <CaptionsIcon aria-hidden className="size-6 shrink-0" />
              Captions appear when someone speaks.
            </li>
          )}
          {captions.map(({ id, isMine, name, text }) => (
            // The newest one fills the list, so no earlier line is cut in half above it. Scroll up to read those.
            <li
              key={id}
              className="flex shrink-0 items-center gap-3.5 text-code-comment last:min-h-full last:text-primary-foreground motion-safe:animate-in motion-safe:duration-300 motion-safe:fade-in-0 lg:gap-4"
            >
              <span aria-hidden className="shrink-0 self-start lg:[&>*]:size-11 short:[&>*]:size-9">
                {isMine ? <RoomFace name={firstName} interviewers={[]} /> : renderFace(name)}
              </span>
              <div className="min-w-0">
                <p
                  className={cn('text-sm leading-tight font-bold', isMine ? 'text-code-keyword' : 'text-code-function')}
                >
                  {isMine ? 'You' : name}
                </p>
                <p className="text-lg leading-[1.4] break-words lg:text-xl lg:leading-[1.4]">{text}</p>
              </div>
            </li>
          ))}
        </RoomLog>
      </div>
    </section>
  );
}
