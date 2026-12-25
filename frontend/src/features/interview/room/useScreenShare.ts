import {
  DisconnectReason,
  LocalVideoTrack,
  RoomEvent,
  Track,
  TrackEvent,
  type LocalTrack,
  type Room,
} from 'livekit-client';
import { useEffect, useEffectEvent, useRef, useState } from 'react';

import { notify } from '@/lib/notify';

import type { Note } from '../useBrowserEvents';

// TypeScript does not know it yet, and only Chromium has it.
type CaptureControllerWindow = Window & {
  CaptureController?: new () => { setFocusBehavior?: (behavior: 'no-focus-change') => void };
};

/** Keeps the interview in front after choosing a tab or a window. */
function createController() {
  const { CaptureController } = window as CaptureControllerWindow;
  if (!CaptureController) return undefined;
  const controller = new CaptureController();
  try {
    controller.setFocusBehavior?.('no-focus-change');
  } catch {
    // The browser then brings the shared window to the front, and sharing works all the same.
  }
  return controller;
}

function explain(error: unknown) {
  const isRefused = error instanceof Error && error.name === 'NotAllowedError';
  if (isRefused && /system/i.test(error.message)) {
    notify.warning('Your computer does not let this browser share the screen. Allow it in the system settings.');
  } else if (isRefused) {
    // Closing the browser's window is a choice and not a problem.
    notify.info('Your screen is not shared.');
  } else {
    notify.warning('Your screen could not be shared. Please try again.');
  }
}

/** The shared screen. It belongs to one connection: a new one needs a new choice of the candidate. */
export function useScreenShare({ room, isConnected, note }: { room: Room; isConnected: boolean; note: Note }) {
  const [track, setTrack] = useState<LocalVideoTrack | null>(null);
  const [isChoosing, setIsChoosing] = useState(false);
  const isHere = useRef(false);

  useEffect(() => {
    isHere.current = true;
    return () => {
      isHere.current = false;
    };
  }, []);

  const finish = () => {
    setTrack(null);
    note('screen_share_stopped');
  };

  const onEnded = useEffectEvent(finish);
  const onDisconnected = useEffectEvent((reason?: DisconnectReason) => {
    finish();
    // The interview is over
    if (reason === DisconnectReason.ROOM_DELETED || reason === DisconnectReason.ROOM_CLOSED) return;
    notify.warning('Your screen is no longer shared. Share it again when you are connected.');
  });
  useEffect(() => {
    if (!track) return;
    const onReconnected = () => {
      if (room.localParticipant.getTrackPublication(Track.Source.ScreenShare)) return;
      room.localParticipant.publishTrack(track, { source: Track.Source.ScreenShare }).catch(onEnded);
    };
    // Also the browser's own "Stop sharing"
    track.on(TrackEvent.Ended, onEnded);
    room.on(RoomEvent.Disconnected, onDisconnected).on(RoomEvent.Reconnected, onReconnected);
    return () => {
      track.off(TrackEvent.Ended, onEnded);
      room.off(RoomEvent.Disconnected, onDisconnected).off(RoomEvent.Reconnected, onReconnected);
      track.stop();
      setTrack(null);
    };
  }, [room, track]);

  const share = async (asking: Promise<LocalTrack[]>) => {
    let tracks: LocalTrack[] = [];
    try {
      tracks = await asking;
      const [screen] = tracks;
      if (!(screen instanceof LocalVideoTrack)) throw new Error('No picture');
      if (!isHere.current) throw new Error('The page is gone');
      await room.localParticipant.publishTrack(screen, { source: Track.Source.ScreenShare });
      if (!isHere.current || screen.mediaStreamTrack.readyState === 'ended') {
        await room.localParticipant.unpublishTrack(screen, true);
        return;
      }
      setTrack(screen);
      note('screen_share_started', { isSharing: true });
    } catch (error) {
      tracks.forEach((item) => item.stop());
      if (isHere.current) explain(error);
    } finally {
      setIsChoosing(false);
    }
  };

  const toggle = () => {
    if (isChoosing) return;
    if (track) {
      void room.localParticipant.unpublishTrack(track, true).catch(() => undefined);
      finish();
      return;
    }
    if (!isConnected) return;
    // Straight from the click, without an `await` before it: Safari and Firefox refuse it otherwise.
    const asking = room.localParticipant.createScreenTracks({
      audio: false,
      selfBrowserSurface: 'exclude',
      surfaceSwitching: 'include',
      contentHint: 'detail',
      controller: createController(),
    });
    setIsChoosing(true);
    void share(asking);
  };

  return { track, isChoosing, toggle };
}
