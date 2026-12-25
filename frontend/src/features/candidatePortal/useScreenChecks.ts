import { useEffect, useEffectEvent, useState, useSyncExternalStore } from 'react';

import type { WarningInput, WarningType } from './types';

type NewWarning = Omit<WarningInput, 'client_id'>;

/** The monitoring notice promises that a shorter visit to another window is not noted. */
const MIN_OTHER_WINDOW_MS = 2000;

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
const useIsAway = () =>
  useSyncExternalStore(
    subscribeAway,
    () => document.hidden || !document.hasFocus(),
    () => false,
  );

export type LockReason = 'full_screen' | 'away';

/** Why the questions must be covered now, or null. A browser cannot stop people from leaving, only hide the step. */
export function useScreenLock(isOn: boolean): LockReason | null {
  const isFullScreen = useFullScreen();
  const isAway = useIsAway();
  if (!isOn) return null;
  if (isFullScreen === false) return 'full_screen';
  return isAway ? 'away' : null;
}

const selectedLength = () => {
  const field = document.activeElement;
  if (field instanceof HTMLTextAreaElement) return field.selectionEnd - field.selectionStart;
  return document.getSelection()?.toString().length ?? 0;
};

type ScreenChecksOptions = {
  /** Where the candidate is, such as "Question 3". */
  place: string;
  /** Added to this computer's clock to get the server's. */
  offsetMs: number;
  onWarning: (warning: NewWarning) => void;
};

/**
 * Notices what the monitoring notice lists: leaving the page, another window, closing full screen, copy and paste.
 * Copy, paste, dropping text and the right-click menu do not work during a step. Only the kind, time and length are kept, never what was copied. Returns the latest one to show it.
 */
export function useScreenChecks({ place, offsetMs, onWarning }: ScreenChecksOptions): WarningType | null {
  const [latest, setLatest] = useState<WarningType | null>(null);

  const report = useEffectEvent((type: WarningType, startedAt: number, extra: Partial<NewWarning> = {}) => {
    onWarning({ type, place, happened_at: new Date(startedAt + offsetMs).toISOString(), ...extra });
    setLatest(type);
  });

  useEffect(() => {
    let away: { type: 'left_screen' | 'other_window'; since: number } | null = null;

    const leave = () => {
      const type = document.hidden ? 'left_screen' : 'other_window';
      // The window loses focus first, and only then does the page say that it is hidden.
      if (!away) away = { type, since: Date.now() };
      else if (type === 'left_screen') away.type = type;
    };
    const finish = () => {
      if (!away) return;
      const { type, since } = away;
      away = null;
      const ms = Date.now() - since;
      if (type === 'other_window' && ms < MIN_OTHER_WINDOW_MS) return;
      report(type, since, { seconds: Math.round(ms / 1000) });
    };
    const comeBack = () => {
      if (!document.hidden && document.hasFocus()) finish();
    };
    const onVisibility = () => (document.hidden ? leave() : comeBack());
    const onFullScreen = () => {
      if (!document.fullscreenElement) report('closed_full_screen', Date.now());
    };
    const stop = (event: Event) => event.preventDefault();
    const onCopy = (event: ClipboardEvent) => {
      stop(event);
      report('copied', Date.now(), { characters: selectedLength() });
    };
    const onPaste = (event: ClipboardEvent) => {
      stop(event);
      report('pasted', Date.now(), { characters: event.clipboardData?.getData('text').length ?? 0 });
    };

    document.addEventListener('visibilitychange', onVisibility);
    window.addEventListener('blur', leave);
    window.addEventListener('focus', comeBack);
    // Closing the tab while away: the time until now is all there is to know.
    window.addEventListener('pagehide', finish);
    document.addEventListener('fullscreenchange', onFullScreen);
    document.addEventListener('copy', onCopy);
    document.addEventListener('cut', onCopy);
    document.addEventListener('paste', onPaste);
    document.addEventListener('drop', stop);
    document.addEventListener('contextmenu', stop);
    return () => {
      document.removeEventListener('visibilitychange', onVisibility);
      window.removeEventListener('blur', leave);
      window.removeEventListener('focus', comeBack);
      window.removeEventListener('pagehide', finish);
      document.removeEventListener('fullscreenchange', onFullScreen);
      document.removeEventListener('copy', onCopy);
      document.removeEventListener('cut', onCopy);
      document.removeEventListener('paste', onPaste);
      document.removeEventListener('drop', stop);
      document.removeEventListener('contextmenu', stop);
    };
  }, []);

  return latest;
}
