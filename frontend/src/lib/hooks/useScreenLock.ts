import { useEffect, useState, useSyncExternalStore } from 'react';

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
  return () => AWAY_EVENTS.forEach((name) => window.removeEventListener(name, onChange, true));
};
/** True while another tab, window or program has the focus. */
export const useIsAway = () =>
  useSyncExternalStore(
    subscribeAway,
    () => document.hidden || !document.hasFocus(),
    () => false,
  );

/**
 * The click that brings a window back also reaches the page. For this long it must not press what was covered, such
 * as an answer or "Finish".
 */
const RETURN_MS = 250;

/** True while they are away, and for a moment after they come back. */
function useIsAwayOrReturning() {
  const isAway = useIsAway();
  const [isHeld, setIsHeld] = useState(isAway);
  if (isAway && !isHeld) setIsHeld(true);
  useEffect(() => {
    if (isAway) return;
    const timer = setTimeout(() => setIsHeld(false), RETURN_MS);
    return () => clearTimeout(timer);
  }, [isAway]);
  return isAway || isHeld;
}

export type LockReason = 'full_screen' | 'away';

/** Why the questions must be covered now, or null. A browser cannot stop people from leaving, only hide the step. */
export function useScreenLock(isOn: boolean): LockReason | null {
  const isFullScreen = useFullScreen();
  const isAway = useIsAwayOrReturning();
  if (!isOn) return null;
  // First, because nobody can open full screen from another window.
  if (isAway) return 'away';
  return isFullScreen === false ? 'full_screen' : null;
}
