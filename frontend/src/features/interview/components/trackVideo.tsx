'use client';

import type { LocalTrack } from 'livekit-client';
import { useEffect, useRef, type ComponentProps } from 'react';

type TrackVideoProps = Omit<ComponentProps<'video'>, 'ref' | 'src'> & { track: LocalTrack };

/** The candidate's own camera or screen, before and during the call. */
export function TrackVideo({ track, ...props }: TrackVideoProps) {
  const ref = useRef<HTMLVideoElement>(null);
  useEffect(() => {
    const video = ref.current;
    if (!video) return;
    track.attach(video);
    return () => void track.detach(video);
  }, [track]);
  return <video ref={ref} autoPlay muted playsInline {...props} />;
}
