'use client';

import type { LocalVideoTrack } from 'livekit-client';
import { CheckIcon, LoaderCircleIcon, RotateCwIcon, VideoOffIcon } from 'lucide-react';
import { useState } from 'react';

import { Panel } from '@/components/panel';
import { ProgressBar } from '@/components/progressBar';
import { SplitLayout } from '@/components/splitLayout';
import { cn } from '@/lib/utils';

import type { InterviewInfo, RoomNotice, ScanTask } from '../types';
import { useClock } from '../useClock';
import { useFocusOnMount } from '../useFocusOnMount';
import { InterviewShell } from './interviewShell';
import { RoomNotices } from './roomNotices';
import { TrackVideo } from './trackVideo';

const PARTS = [
  { name: 'Left side', text: 'Turn slowly to your left.' },
  { name: 'Behind you', text: 'Keep turning, and show what is behind you.' },
  { name: 'Right side', text: 'Now show your right side.' },
  { name: 'Your desk', text: 'Now tilt the camera down to your desk.' },
];

type RoomScanProps = {
  info: Pick<InterviewInfo, 'job_title' | 'company'>;
  scan: ScanTask;
  /** The server looks at the camera now. */
  isScanning: boolean;
  isReconnecting: boolean;
  /** Null while the camera is off. */
  track: LocalVideoTrack | null;
  notices: RoomNotice[];
};

/** In the call, before the interviewer comes: the candidate shows the room with the camera. */
export function RoomScan({ info, scan, isScanning, isReconnecting, track, notices }: RoomScanProps) {
  const headingRef = useFocusOnMount<HTMLHeadingElement>();
  // The guide keeps its time when a check in between fails or the connection drops.
  const [hasStarted, setHasStarted] = useState(isScanning);
  if (isScanning && !hasStarted) setHasStarted(true);

  return (
    <InterviewShell
      aside={
        <p className="font-bold">
          {info.job_title}, {info.company}
        </p>
      }
    >
      <div className="space-y-2">
        <h1 ref={headingRef} tabIndex={-1} className="outline-none">
          Show us your room
        </h1>
        <p className="max-w-3xl text-lg">
          Turn your camera or laptop slowly in a full circle, then show your desk. It takes about {scan.seconds}{' '}
          seconds, and your interviewer comes right after it.
        </p>
      </div>
      <RoomNotices notices={notices} />
      <SplitLayout className="panel:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)] panel:gap-8">
        <div className="relative aspect-16/10 overflow-hidden rounded-xl bg-secondary">
          {track ? (
            // Not mirrored: people point the camera at the room, so left has to be left.
            <TrackVideo track={track} aria-label="Your camera" className="absolute inset-0 size-full object-cover" />
          ) : (
            <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 p-5 text-center">
              <VideoOffIcon aria-hidden className="size-10" />
              <p className="font-bold">Your camera is not in the call yet</p>
            </div>
          )}
        </div>
        {hasStarted ? (
          <ScanGuide scan={scan} isReconnecting={isReconnecting} />
        ) : (
          <ScanParts
            elapsedS={0}
            partS={1}
            isStarted={false}
            text={
              isReconnecting ? 'You are offline. We connect you again.' : 'Get ready. It starts by itself in a moment.'
            }
          />
        )}
      </SplitLayout>
    </InterviewShell>
  );
}

/** Only leads through the room by time. Whether something was seen is up to the server. */
function ScanGuide({ scan, isReconnecting }: { scan: ScanTask; isReconnecting: boolean }) {
  const [startedAt] = useState(() => Date.now());
  const elapsedS = Math.max(0, useClock() - startedAt) / 1000;
  // The page hears of the start up to one check late.
  const partS = Math.max(2, (scan.seconds - scan.check_every_seconds) / PARTS.length);
  const part = PARTS.at(Math.floor(elapsedS / partS));
  const text = part?.text ?? 'Thank you. Put your computer back. Your interviewer comes in a moment.';
  return (
    <ScanParts
      elapsedS={elapsedS}
      partS={partS}
      isStarted
      text={isReconnecting ? 'You are offline. We connect you again.' : text}
    />
  );
}

type ScanPartsProps = { elapsedS: number; partS: number; isStarted: boolean; text: string };

function ScanParts({ elapsedS, partS, isStarted, text }: ScanPartsProps) {
  const Icon = isStarted ? RotateCwIcon : LoaderCircleIcon;
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <Panel tone="sun">
        <p role="status" className="flex items-center gap-3 text-lg font-bold">
          <Icon
            aria-hidden
            className={cn('size-6 shrink-0', !isStarted && 'animate-spin motion-reduce:animate-none')}
          />
          {text}
        </p>
      </Panel>
      <ul className="flex flex-col gap-4">
        {PARTS.map(({ name }, index) => {
          const percent = Math.min(100, Math.max(0, ((elapsedS - index * partS) / partS) * 100));
          return (
            <li key={name} className="flex flex-col gap-1.5">
              <span className="flex items-center gap-2 font-bold">
                {name}
                {percent === 100 && <CheckIcon role="img" aria-label="Done" className="size-5 text-primary" />}
              </span>
              <ProgressBar value={percent} label={name} />
            </li>
          );
        })}
      </ul>
    </div>
  );
}
