import { useEffect, useEffectEvent, useRef, useState } from 'react';

import { notify } from '@/lib/notify';

import type { WarningInput, WarningType } from './types';

type NewWarning = Omit<WarningInput, 'client_id'>;

/** The monitoring notice promises that a shorter visit to another window is not noted. */
const MIN_OTHER_WINDOW_MS = 2000;

const warnPasteIsOff = () => notify.warning('You cannot paste here. Please type your answer.', 'paste-off');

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
  /**
   * False when the step needs other programs, such as a task that asks for a file. Copy and paste then work and are
   * only noted, and another window or closing full screen is not noted.
   */
  isStrict?: boolean;
  onWarning: (warning: NewWarning) => void;
};

/**
 * Notices what the monitoring notice lists: leaving the page, another window, closing full screen, copy and paste.
 * Copy, paste, dropping text and the right-click menu do not work during a step. Only the kind, time and length are kept, never what was copied. `latest` is the last one, to show it.
 * `finishAbsence` notes an absence that still goes on: after submitting, the server takes no more notes.
 */
export function useScreenChecks({ place, offsetMs, isStrict = true, onWarning }: ScreenChecksOptions) {
  const [latest, setLatest] = useState<WarningType | null>(null);
  const finishNow = useRef<() => void>(undefined);

  const report = useEffectEvent((type: WarningType, startedAt: number, extra: Partial<NewWarning> = {}) => {
    onWarning({ type, place, happened_at: new Date(startedAt + offsetMs).toISOString(), ...extra });
    setLatest(type);
  });
  const isStrictNow = useEffectEvent(() => isStrict);

  useEffect(() => {
    let away: { type: 'left_screen' | 'other_window'; since: number } | null = null;

    const leave = () => {
      // A frame on this page took the focus, such as the preview of a project. Nobody left.
      if (!document.hidden && document.hasFocus()) return;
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
      if (type === 'other_window' && (!isStrictNow() || ms < MIN_OTHER_WINDOW_MS)) return;
      report(type, since, { seconds: Math.round(ms / 1000) });
    };
    finishNow.current = finish;
    const comeBack = () => {
      if (!document.hidden && document.hasFocus()) finish();
    };
    const onVisibility = () => (document.hidden ? leave() : comeBack());
    const onFullScreen = () => {
      if (!document.fullscreenElement && isStrictNow()) report('closed_full_screen', Date.now());
    };
    const stop = (event: Event) => {
      if (isStrictNow()) event.preventDefault();
    };
    const onCopy = (event: ClipboardEvent) => {
      stop(event);
      report('copied', Date.now(), { characters: selectedLength() });
    };
    const onPaste = (event: ClipboardEvent) => {
      stop(event);
      report('pasted', Date.now(), { characters: event.clipboardData?.getData('text').length ?? 0 });
      if (isStrictNow()) warnPasteIsOff();
    };
    const onDrop = (event: DragEvent) => {
      stop(event);
      if (isStrictNow()) warnPasteIsOff();
    };
    // Leaving from inside a frame sends no event to this window.
    const timer = setInterval(() => (document.hidden || !document.hasFocus() ? leave() : comeBack()), 1000);

    document.addEventListener('visibilitychange', onVisibility);
    window.addEventListener('blur', leave);
    window.addEventListener('focus', comeBack);
    // Closing the tab while away: the time until now is all there is to know.
    window.addEventListener('pagehide', finish);
    document.addEventListener('fullscreenchange', onFullScreen);
    document.addEventListener('copy', onCopy);
    document.addEventListener('cut', onCopy);
    document.addEventListener('paste', onPaste);
    document.addEventListener('drop', onDrop);
    document.addEventListener('contextmenu', stop);
    return () => {
      clearInterval(timer);
      document.removeEventListener('visibilitychange', onVisibility);
      window.removeEventListener('blur', leave);
      window.removeEventListener('focus', comeBack);
      window.removeEventListener('pagehide', finish);
      document.removeEventListener('fullscreenchange', onFullScreen);
      document.removeEventListener('copy', onCopy);
      document.removeEventListener('cut', onCopy);
      document.removeEventListener('paste', onPaste);
      document.removeEventListener('drop', onDrop);
      document.removeEventListener('contextmenu', stop);
    };
  }, []);

  return { latest, finishAbsence: () => finishNow.current?.() };
}
