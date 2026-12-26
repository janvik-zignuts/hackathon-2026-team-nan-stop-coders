'use client';

import type { ReactNode } from 'react';

import { cn } from '@/lib/utils';

import type { StepPosition } from '../types';
import { useFocusOnMount } from '../useFocusOnMount';
import { LobbyBand } from './lobbyBand';

type StepHeroProps = {
  position: StepPosition;
  /** Put the words that matter in `HeroAccent`. */
  title: ReactNode;
  text: ReactNode;
  picture?: ReactNode;
  /** Reads the title and the text aloud when they change. */
  isLive?: boolean;
  /** Stays outside of what is read aloud, such as a countdown. */
  children?: ReactNode;
};

/** The teal opening of each step before the call. */
export function StepHero({ position, title, text, picture, isLive = false, children }: StepHeroProps) {
  const headingRef = useFocusOnMount<HTMLHeadingElement>();
  return (
    <LobbyBand
      className={cn(
        'grid grid-cols-[minmax(0,1fr)] items-center gap-5 px-6 panel:px-10',
        // The picture stands on the lower edge.
        picture ? 'pt-7 panel:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] panel:gap-8 panel:pt-9' : 'py-7 panel:py-9',
      )}
    >
      <div className={cn('flex min-w-0 flex-col items-start gap-4', picture && 'panel:pb-9')}>
        <p className="rounded-full bg-primary-hover px-3.5 py-1 text-sm font-bold">
          Step {position.number} of {position.total} · {position.name}
        </p>
        <div role={isLive ? 'status' : undefined} className="space-y-2">
          <h1 ref={headingRef} tabIndex={-1} className="wrap-anywhere outline-none">
            {title}
          </h1>
          <p className="max-w-2xl text-lg">{text}</p>
        </div>
        {children}
      </div>
      {picture}
    </LobbyBand>
  );
}

/** The highlighted words in the title of a `StepHero`. */
export const HeroAccent = ({ children }: { children: ReactNode }) => <span className="text-sun">{children}</span>;
