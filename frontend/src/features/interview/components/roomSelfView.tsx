import type { LocalVideoTrack } from 'livekit-client';
import { MicOffIcon, VideoOffIcon } from 'lucide-react';
import type { ReactNode } from 'react';

import { cn } from '@/lib/utils';

import { TrackVideo } from './trackVideo';

const TILE =
  'absolute top-3.5 z-20 w-22 overflow-hidden rounded-lg border-3 border-background bg-secondary text-secondary-foreground @3xl:top-5 @3xl:w-50 @3xl:rounded-[20px]';

function Tag({ children }: { children: ReactNode }) {
  return (
    <span className="absolute bottom-1 left-1 flex min-h-6 items-center gap-1.5 rounded-full bg-primary-hover px-2 text-sm font-bold text-primary-foreground @3xl:bottom-2 @3xl:left-2 @3xl:min-h-7 @3xl:px-2.5 [&_svg]:size-4">
      {children}
    </span>
  );
}

type RoomSelfViewProps = { track: LocalVideoTrack | null; isMicrophoneOn: boolean };

/**
 * The candidate's own camera. The video stays in the page for the whole call, also behind the chat and during a
 * pause: iPhones freeze a camera whose video was taken away.
 */
export function RoomSelfView({ track, isMicrophoneOn }: RoomSelfViewProps) {
  return (
    <div data-glide className={cn(TILE, 'right-3.5 aspect-square @3xl:right-5 @3xl:aspect-16/10')}>
      {track ? (
        <TrackVideo track={track} aria-label="Your camera" className="size-full -scale-x-100 object-cover" />
      ) : (
        <span className="grid size-full place-items-center pb-5">
          <VideoOffIcon aria-hidden className="size-7 @3xl:size-9" />
          <span className="sr-only">Your camera is off</span>
        </span>
      )}
      <Tag>
        {!isMicrophoneOn && <MicOffIcon aria-hidden />}
        You
        {!isMicrophoneOn && <span className="sr-only">, microphone off</span>}
      </Tag>
    </div>
  );
}

/** What the interviewers see. Only where there is room for it. */
export function RoomScreenView({ track }: { track: LocalVideoTrack }) {
  return (
    <div data-glide className={cn(TILE, 'left-5 hidden aspect-16/10 @3xl:block')}>
      <TrackVideo track={track} aria-label="The screen you share" className="size-full object-contain" />
      <Tag>Your screen</Tag>
    </div>
  );
}
