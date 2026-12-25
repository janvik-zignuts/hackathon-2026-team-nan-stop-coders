import { useLocalParticipant } from '@livekit/components-react';
import { Track, type LocalAudioTrack, type LocalVideoTrack, type Room } from 'livekit-client';
import { useEffect, useRef, useState } from 'react';

import { useMedia } from '../media/useMedia';
import type { MediaKind, MediaStore } from '../types';

const SOURCES = { microphone: Track.Source.Microphone, camera: Track.Source.Camera } as const;

type OwnTrack = LocalAudioTrack | LocalVideoTrack;
type PublishedDeviceOptions = {
  room: Room;
  media: MediaStore;
  kind: MediaKind;
  /** False when the interview does not use this device. */
  isNeeded: boolean;
  isConnected: boolean;
  /** Off for now, such as in a pause. The candidate's own wish comes back after it. */
  isHeld?: boolean;
};

/** Brings the room in line with the wish. It can run again at any time: what is already right stays. */
async function bringIntoRoom(room: Room, kind: MediaKind, track: OwnTrack | null, isWanted: boolean) {
  const { localParticipant } = room;
  const source = SOURCES[kind];
  const published = localParticipant.getTrackPublication(source)?.track;
  // A retry can make another track. The media store stops the old one.
  if (published && published !== track) await localParticipant.unpublishTrack(published, false);
  if (!track) return;

  // Before publishing, so nothing is heard that should not be.
  if (!isWanted) await track.mute();
  else if (track.isMuted) await track.unmute();
  // LiveKit stops our tracks when the browser puts the page aside.
  else if (track.mediaStreamTrack.readyState === 'ended') await track.restartTrack();

  // A muted microphone is also published, so the interviewers know that it is off. A camera that is off gives no picture.
  if (published !== track && (isWanted || kind === 'microphone'))
    await localParticipant.publishTrack(track, { source });
}

/** The candidate's microphone or camera in the room. The track itself belongs to the media store. */
export function usePublishedDevice(options: PublishedDeviceOptions) {
  const { room, media, kind, isNeeded, isConnected, isHeld = false } = options;
  const { status, track, issue } = useMedia(media)[kind];
  // Draws again for every change of the own tracks.
  const { isMicrophoneEnabled, isCameraEnabled } = useLocalParticipant({ room });
  // A new object for each click, so the same wish can be tried again.
  const [wish, setWish] = useState({ isOn: true });
  const [hasFailed, setHasFailed] = useState(false);
  const queue = useRef(Promise.resolve());

  const isOn = kind === 'microphone' ? isMicrophoneEnabled : isCameraEnabled;
  const isPublished = room.localParticipant.getTrackPublication(SOURCES[kind]) !== undefined;
  const isWanted = wish.isOn && !isHeld;

  useEffect(() => {
    if (!isNeeded) return;
    if (!isConnected) {
      // What still runs belongs to the lost connection, and may never finish.
      queue.current = Promise.resolve();
      return;
    }
    let isCurrent = true;
    // One after the other: a pause can come while the track is still being published.
    queue.current = queue.current
      .then(() => (isCurrent ? bringIntoRoom(room, kind, track, isWanted) : undefined))
      .then(
        () => {
          if (isCurrent) setHasFailed(false);
        },
        () => {
          if (isCurrent) setHasFailed(true);
        },
      );
    return () => {
      isCurrent = false;
    };
  }, [room, kind, track, wish, isWanted, isNeeded, isConnected]);

  /** Call it from a click: the browser may ask for permission. */
  const retry = async () => {
    await media.retry(kind);
    setWish({ isOn: true });
  };

  return {
    isOn,
    isBusy: status === 'asking' || (isConnected && track !== null && wish.isOn && !isPublished && !hasFailed),
    track,
    status,
    issue,
    /** The device works, but the room did not take it. */
    hasFailed: hasFailed && status === 'on',
    retry: () => void retry(),
    toggle: () => {
      if (isHeld) return;
      if (isOn) setWish({ isOn: false });
      else if (status === 'on') setWish({ isOn: true });
      else void retry();
    },
  };
}

export type PublishedDevice = ReturnType<typeof usePublishedDevice>;
