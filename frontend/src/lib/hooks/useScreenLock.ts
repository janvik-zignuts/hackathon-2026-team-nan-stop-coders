import { useEffect, useEffectEvent, useRef, useState, useSyncExternalStore } from 'react';

const subscribeFullScreen = (onChange: () => void) => {
  document.addEventListener('fullscreenchange', onChange);
  return () => document.removeEventListener('fullscreenchange', onChange);
};

/** Chrome and Edge only. The page then gets the keys that open or change tabs, and Escape has to be held down. */
const keyboard = () => (navigator as { keyboard?: { lock?: () => Promise<void> } }).keyboard;

/** Call it right after a click. False when the browser refused. True on an iPhone, which has no full screen. */
export async function openFullScreen(): Promise<boolean> {
  if (!document.fullscreenEnabled) return true;
  try {
    await document.documentElement.requestFullscreen({ navigationUI: 'hide' });
  } catch {
    return false;
  }
  await keyboard()
    ?.lock?.()
    .catch(() => {});
  return true;
}
export const closeFullScreen = () =>
  document.fullscreenElement ? document.exitFullscreen().catch(() => {}) : Promise.resolve();

/** `isFullScreen` is null where the browser has no full screen. */
export const useFullScreen = () =>
  useSyncExternalStore(
    subscribeFullScreen,
    () => (document.fullscreenEnabled ? !!document.fullscreenElement : null),
    () => null,
  );

const AWAY_EVENTS = ['blur', 'focus', 'visibilitychange'];
const subscribeAway = (onChange: () => void) => {
  // Capture: `visibilitychange` belongs to the document, and the window sees it here too.
  AWAY_EVENTS.forEach((name) => window.addEventListener(name, onChange, true));
  // Leaving from inside a frame, such as the preview of a project, sends no event to this window.
  const timer = setInterval(onChange, 1000);
  return () => {
    clearInterval(timer);
    AWAY_EVENTS.forEach((name) => window.removeEventListener(name, onChange, true));
  };
};
/** True while another tab, window or program has the focus. */
export const useIsAway = () =>
  useSyncExternalStore(
    subscribeAway,
    () => document.hidden || !document.hasFocus(),
    () => false,
  );

/** How long people see that their visit to another tab or window was noticed. Also for `LeaveWarning`. */
export const RETURN_NOTICE_MS = 3000;
/**
 * The click that brings a window back also reaches the page. For at least this long it must not press what was
 * covered, such as an answer or "Finish".
 */
const RETURN_CLICK_MS = 250;
/** The browser can take the focus for a moment by itself, such as when full screen opens. */
const MIN_AWAY_MS = 500;

/**
 * `away`: the page is not in use. `returned`: they are back and read that it was noticed. `full_screen`: here, but
 * not in full screen.
 */
export type LockReason = 'full_screen' | 'away' | 'returned';

type ScreenLockOptions = {
  /** False while people may leave, such as in a pause. */
  isOn: boolean;
  /** The browser asks for the camera or the microphone. That takes the focus, but nobody left. */
  isAsking: boolean;
};

/** Why the questions must be covered now, or null. A browser cannot stop people from leaving, only hide the step. */
export function useScreenLock({ isOn, isAsking }: ScreenLockOptions): LockReason | null {
  const isFullScreen = useFullScreen();
  const isAway = useIsAway();
  /** What stays for a while after they are back. */
  const [held, setHeld] = useState<'away' | 'returned' | null>(null);
  if (isAway && held !== 'away') setHeld('away');

  /** False when the page opened in the background: nobody left it then. */
  const wasHere = useRef(false);
  /** Kept outside state for the clean-up below. */
  const isNoticeOpen = useRef(false);

  const isExcused = useEffectEvent(() => isAsking || !isOn);
  useEffect(() => {
    if (!isAway) {
      wasHere.current = true;
      return;
    }
    // As in `useLeaveLimit`: it matters how the absence starts, not when a pause ends during it.
    const mayLeave = !wasHere.current || isExcused();
    const startedAt = performance.now();
    let wasHidden = document.hidden;
    const onVisibility = () => {
      if (document.hidden) wasHidden = true;
    };
    document.addEventListener('visibilitychange', onVisibility);
    return () => {
      document.removeEventListener('visibilitychange', onVisibility);
      const hasLeft = wasHidden || performance.now() - startedAt >= MIN_AWAY_MS;
      // A short loss of the focus must not cut off a notice that is still being read.
      if (!isNoticeOpen.current && (!hasLeft || mayLeave)) return;
      isNoticeOpen.current = true;
      setHeld('returned');
    };
  }, [isAway]);

  useEffect(() => {
    if (isAway || !held) return;
    const timer = setTimeout(
      () => {
        isNoticeOpen.current = false;
        setHeld(null);
      },
      held === 'returned' ? RETURN_NOTICE_MS : RETURN_CLICK_MS,
    );
    return () => clearTimeout(timer);
  }, [isAway, held]);

  if (!isOn) return null;
  // Before full screen, because nobody can open that from another window.
  if (isAway) return 'away';
  return held ?? (isFullScreen === false ? 'full_screen' : null);
}
