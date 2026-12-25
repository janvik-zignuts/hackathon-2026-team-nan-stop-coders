import { useEffect, useEffectEvent, useRef, useState } from 'react';

import { useIsAway } from './useScreenLock';

/** The first time is only a warning. The next one hands the step in. */
const ALLOWED_LEAVES = 1;
/** The monitoring notice promises that a shorter visit to another window does not count. A hidden page counts at once. */
const MIN_OTHER_WINDOW_MS = 2000;

const keyOf = (id: string) => `verviq-leaves-${id}`;

function readLeaves(id: string): number {
  try {
    return Number(localStorage.getItem(keyOf(id))) || 0;
  } catch {
    return 0;
  }
}

function saveLeaves(id: string, count: number) {
  try {
    localStorage.setItem(keyOf(id), String(count));
  } catch {
    // Storage can be blocked. The count then lasts until the page is loaded again.
  }
}

/** For the last screen: true when the step was handed in because the person left too often. */
export const hasLeftTooOften = (id: string) => readLeaves(id) > ALLOWED_LEAVES;

type LeaveLimitOptions = {
  /** One attempt or session. The count is kept for it, also when the page is loaded again. */
  id: string;
  /** Off while people may leave, such as in a pause. */
  isOn: boolean;
  /** The browser is asking for the camera. That takes the focus, but nobody left. */
  isAsking?: boolean;
  /** Runs once when the limit is passed, and again after a reload if the step is still open. */
  onLimit: () => void;
};

/**
 * Counts how often someone opens another tab or window. One absence counts once, however many windows they look at.
 * This runs in the candidate's browser, so it stops honest people and not everyone: the server does not check it.
 */
export function useLeaveLimit({ id, isOn, isAsking = false, onLimit }: LeaveLimitOptions) {
  const [count, setCount] = useState(() => readLeaves(id));
  const [isWarned, setIsWarned] = useState(false);
  const isAway = useIsAway();
  const wasHere = useRef(false);
  const isWarningDue = useRef(false);
  const isUnloading = useRef(false);

  const isCounting = useEffectEvent(() => isOn);
  const isAskingNow = useEffectEvent(() => isAsking);
  const add = useEffectEvent(() => {
    const next = count + 1;
    saveLeaves(id, next);
    setCount(next);
    isWarningDue.current = next <= ALLOWED_LEAVES;
  });

  // Loading the page again also hides it for a moment, and that is not another tab. `pagehide` comes first.
  useEffect(() => {
    const onHide = () => {
      isUnloading.current = true;
    };
    const onShow = () => {
      isUnloading.current = false;
    };
    window.addEventListener('pagehide', onHide);
    window.addEventListener('pageshow', onShow);
    return () => {
      window.removeEventListener('pagehide', onHide);
      window.removeEventListener('pageshow', onShow);
    };
  }, []);

  useEffect(() => {
    if (!isAway) {
      wasHere.current = true;
      // Shown when they are back, because nobody sees it before.
      if (isWarningDue.current) setIsWarned(true);
      isWarningDue.current = false;
      return;
    }
    // Leaving counts only when it starts in the step, and not when a pause ends while they are away.
    if (!wasHere.current || !isCounting()) return;

    let isCounted = false;
    const leave = () => {
      if (isCounted || isUnloading.current || !isCounting()) return;
      isCounted = true;
      add();
    };
    const onVisibility = () => {
      if (document.hidden) leave();
    };
    onVisibility();
    const timer = setTimeout(() => {
      if (!isAskingNow()) leave();
    }, MIN_OTHER_WINDOW_MS);
    document.addEventListener('visibilitychange', onVisibility);
    return () => {
      clearTimeout(timer);
      document.removeEventListener('visibilitychange', onVisibility);
    };
  }, [isAway]);

  const isOverLimit = count > ALLOWED_LEAVES;
  const handIn = useEffectEvent(onLimit);
  useEffect(() => {
    if (isOverLimit) handIn();
  }, [isOverLimit]);

  return {
    count,
    isOverLimit,
    /** For `ScreenCover`: open after the first time, until the person closes it. */
    warning: { isOpen: isWarned && !isOverLimit, onClose: () => setIsWarned(false) },
  };
}
