'use client';

import { CameraIcon } from 'lucide-react';
import type { ReactNode } from 'react';

import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

import type { MediaState } from '../types';
import { TrackVideo } from './trackVideo';

const getCameraTitle = ({ status, issue }: MediaState['camera']) => {
  if (status === 'off') return 'Your camera picture shows here';
  if (status === 'problem') return issue?.title ?? 'Your camera did not start';
  return 'Turning on your camera';
};

type CameraPictureProps = {
  camera: MediaState['camera'];
  /** The first picture arrived. */
  onSeen: (video: HTMLVideoElement) => void;
  /** Called from a click, so the browser may ask for permission. */
  onTurnOn: () => void;
  className?: string;
  /** Lies over the picture, and only shows with it. */
  children?: ReactNode;
};

/** The candidate's own camera before the call, as in a mirror, or a button to turn it on. */
export function CameraPicture({ camera, onSeen, onTurnOn, className, children }: CameraPictureProps) {
  // Stays on screen while another camera starts.
  const track = camera.status === 'on' || camera.status === 'asking' ? camera.track : null;
  return (
    <div className={cn('relative aspect-16/10 overflow-hidden rounded-xl bg-secondary', className)}>
      {track ? (
        <>
          <TrackVideo
            track={track}
            onLoadedData={(event) => onSeen(event.currentTarget)}
            aria-label="Your camera"
            className="absolute inset-0 size-full -scale-x-100 object-cover"
          />
          {children}
        </>
      ) : (
        <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 p-5 text-center">
          <span className="grid size-18 place-items-center rounded-full bg-background">
            <CameraIcon aria-hidden className="size-8" />
          </span>
          <p className="font-bold">{getCameraTitle(camera)}</p>
          {(camera.status === 'off' || camera.status === 'problem') && (
            <Button type="button" onClick={onTurnOn}>
              Turn on the camera
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
