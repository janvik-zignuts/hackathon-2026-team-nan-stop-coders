import { useEffect, useEffectEvent, useState } from 'react';

import type { RoomTime } from '../types';

/**
 * The moderator normally says goodbye in this time, and the call then counts as complete. If the page ended it at
 * once, the report would say that the candidate stopped early.
 */
const GOODBYE_MS = 20_000;
/** After a lost connection our time can be too old. The interviewers send the right one within a moment. */
const RESYNC_MS = 2000;

const keyOf = (id: string) => `verviq-time-up-${id}`;

function saveTimeUp(id: string) {
  try {
    localStorage.setItem(keyOf(id), '1');
  } catch {
    // Storage can be blocked. The last screen then only knows what the server says.
  }
}

/** For the last screen: true when the time ran out, also when the page had to end the call after it. */
export function hasRunOutOfTime(id: string): boolean {
  try {
    return localStorage.getItem(keyOf(id)) !== null;
  } catch {
    return false;
  }
}

type TimeUpOptions = {
  /** Of the call. That its time ran out is kept for it, also when the page is loaded again. */
  id: string;
  time: Pick<RoomTime, 'leftS' | 'syncedAt'> | null;
  /** The time runs, and the call ends with it. */
  isOn: boolean;
  /** The call already ends, or this page cannot end it. */
  isHeld: boolean;
  /** The time is over and the call still goes on. */
  onOverdue: () => void;
};

/** True from the moment the time is over. The call then closes by itself, or `onOverdue` closes it. */
export function useTimeUp({ id, time, isOn, isHeld, onOverdue }: TimeUpOptions): boolean {
  const [isTimeUp, setIsTimeUp] = useState(false);
  const leftS = time?.leftS ?? null;
  const syncedAt = time?.syncedAt ?? 0;

  const finish = useEffectEvent(() => {
    saveTimeUp(id);
    setIsTimeUp(true);
  });
  useEffect(() => {
    if (!isOn || leftS === null) return;
    const leftMs = leftS * 1000 - (Date.now() - syncedAt);
    const isOutdated = leftS > 0 && leftMs <= 0;
    const timer = setTimeout(() => finish(), isOutdated ? RESYNC_MS : Math.max(0, leftMs));
    return () => clearTimeout(timer);
  }, [isOn, leftS, syncedAt]);

  const close = useEffectEvent(onOverdue);
  useEffect(() => {
    if (!isTimeUp || isHeld) return;
    const timer = setTimeout(() => close(), GOODBYE_MS);
    return () => clearTimeout(timer);
  }, [isTimeUp, isHeld]);

  return isTimeUp;
}
