import { useConnectionState } from '@livekit/components-react';
import { ConnectionState, DisconnectReason, RoomEvent, type Room } from 'livekit-client';
import { useEffect, useEffectEvent, useRef, useState } from 'react';

import type { JoinDetails } from '../types';
import type { Note } from '../useBrowserEvents';

/** LiveKit has already tried for about 40 seconds before these. */
const RETRY_DELAYS_MS = [1000, 3000, 8000];
/** The last answer can still arrive. */
const GIVE_UP_MS = 3000;
/** A connection that held this long was good, so the next loss gets all its tries again. */
const STABLE_MS = 30_000;

type RoomConnectionOptions = {
  room: Room;
  details: JoinDetails;
  /** The interview ends or has ended, so nothing connects again. */
  isOver: boolean;
  isRejoining: boolean;
  onRejoin: () => void;
  /** The interviewers closed the room. */
  onRoomClosed: () => void;
  note: Note;
};

/**
 * Keeps the page in the room. LiveKit repairs a short loss itself. After that we ask for a new token a few times,
 * and then the candidate has to do it. One `room` serves every token, so the call keeps its state.
 */
export function useRoomConnection(options: RoomConnectionOptions) {
  const { room, isOver, isRejoining, onRejoin, onRoomClosed, note } = options;
  const { url, token } = options.details;
  const connection = useConnectionState(room);
  const [hasConnected, setHasConnected] = useState(false);
  // Belongs to one token, so a new one starts without it.
  const [lost, setLost] = useState<{ token: string; isReplaced: boolean } | null>(null);
  const [lostAt, setLostAt] = useState<number | null>(null);
  const [attempts, setAttempts] = useState(0);
  const connectedAt = useRef<number | null>(null);
  const isAway = useRef(false);

  const isLost = lost?.token === token;
  const isReplaced = isLost && lost.isReplaced;

  const startAway = () => {
    if (isAway.current) return;
    isAway.current = true;
    setLostAt(Date.now());
    if (hasConnected) note('connection_lost');
  };

  const follow = useEffectEvent((state: ConnectionState) => {
    if (state === ConnectionState.Reconnecting || state === ConnectionState.SignalReconnecting) startAway();
    if (state !== ConnectionState.Connected) return;
    if (isAway.current && hasConnected) note('connection_back');
    isAway.current = false;
    connectedAt.current = Date.now();
    setHasConnected(true);
    setLostAt(null);
  });

  const lose = useEffectEvent((reason?: DisconnectReason) => {
    if (reason === DisconnectReason.ROOM_DELETED || reason === DisconnectReason.ROOM_CLOSED) {
      onRoomClosed();
      return;
    }
    if (isLost) return;
    const isTakenOver = reason === DisconnectReason.DUPLICATE_IDENTITY;
    if (!isTakenOver) startAway();
    if (connectedAt.current !== null && Date.now() - connectedAt.current > STABLE_MS) setAttempts(0);
    connectedAt.current = null;
    setLost({ token, isReplaced: isTakenOver });
  });

  useEffect(() => {
    let isCurrent = true;
    const onDisconnected = (reason?: DisconnectReason) => {
      // Our own, from the clean-up below or from leaving the page
      if (reason !== DisconnectReason.CLIENT_INITIATED) lose(reason);
    };
    const onPageHide = () => void room.disconnect(false);
    // The browser can keep a page that was left or put aside, and show it again.
    const onPageBack = () => {
      if (room.state === ConnectionState.Disconnected) lose();
    };
    room.on(RoomEvent.ConnectionStateChanged, follow).on(RoomEvent.Disconnected, onDisconnected);
    window.addEventListener('pagehide', onPageHide);
    window.addEventListener('pageshow', onPageBack);
    document.addEventListener('resume', onPageBack);

    room.connect(url, token).then(
      // When the browser blocks it, the room shows a button for it.
      () => room.startAudio().catch(() => undefined),
      () => {
        if (isCurrent) lose();
      },
    );
    return () => {
      isCurrent = false;
      room.off(RoomEvent.ConnectionStateChanged, follow).off(RoomEvent.Disconnected, onDisconnected);
      window.removeEventListener('pagehide', onPageHide);
      window.removeEventListener('pageshow', onPageBack);
      document.removeEventListener('resume', onPageBack);
      // The microphone and the camera belong to the media store, so they stay on.
      void room.disconnect(false);
    };
  }, [room, url, token]);

  const rejoin = useEffectEvent(onRejoin);
  const canRetry = isLost && !isReplaced && !isOver && !isRejoining && attempts <= RETRY_DELAYS_MS.length;
  useEffect(() => {
    if (!canRetry) return;
    const isLast = attempts === RETRY_DELAYS_MS.length;
    const timer = setTimeout(
      () => {
        setAttempts(attempts + 1);
        if (!isLast) rejoin();
      },
      isLast ? GIVE_UP_MS : RETRY_DELAYS_MS[attempts],
    );
    return () => clearTimeout(timer);
  }, [canRetry, attempts]);

  const hasGivenUp = isLost && attempts > RETRY_DELAYS_MS.length;
  return {
    isConnected: connection === ConnectionState.Connected,
    hasConnected,
    isLost,
    /** Needs the whole page and the candidate. */
    problem: isReplaced ? ('replaced' as const) : hasGivenUp ? ('lost' as const) : null,
    /** When the candidate went away, by the clock of this page. */
    lostAt,
  };
}
