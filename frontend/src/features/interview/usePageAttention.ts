import { useEffect, useEffectEvent, useRef } from 'react';

import type { PageEvent } from './roomEvents';
import type { Note } from './useBrowserEvents';

type PageAttentionOptions = {
  tell: (event: PageEvent) => void;
  note: Note;
  isSharing: boolean;
  /** The browser's window for choosing a screen is open. */
  isChoosing: boolean;
  /** The browser asks for the microphone or the camera. */
  isAsking: boolean;
};

/**
 * Notices when the candidate looks at another tab or window. Whoever shares a screen has to do that, and the
 * browser's own questions are not the candidate's doing, so neither counts as leaving.
 */
export function usePageAttention({ tell, note, isSharing, isChoosing, isAsking }: PageAttentionOptions) {
  const hiddenAt = useRef<number | null>(null);
  const wasVisible = useRef(true);

  const tellVisibility = (isVisible: boolean) => {
    wasVisible.current = isVisible;
    tell({ type: 'candidate.visibility_changed', payload: { is_visible: isVisible } });
  };

  const check = useEffectEvent(() => {
    if (!document.hidden && hiddenAt.current !== null) {
      note('page_visible', { seconds: Math.round((Date.now() - hiddenAt.current) / 1000), isSharing });
      hiddenAt.current = null;
    } else if (document.hidden && hiddenAt.current === null && !isChoosing) {
      note('page_hidden', { isSharing });
      hiddenAt.current = Date.now();
    }
    const isVisible = !document.hidden || isSharing || isChoosing;
    if (isVisible !== wasVisible.current) tellVisibility(isVisible);
  });

  const onBlur = useEffectEvent(() => {
    if (!document.hidden && !isChoosing && !isAsking) note('window_blurred', { isSharing });
  });

  useEffect(() => {
    const onChange = () => check();
    const onLeave = () => onBlur();
    document.addEventListener('visibilitychange', onChange);
    window.addEventListener('blur', onLeave);
    return () => {
      document.removeEventListener('visibilitychange', onChange);
      window.removeEventListener('blur', onLeave);
    };
  }, []);

  // The interviewers may already count the seconds to a pause, and only this message stops it.
  const confirmVisible = useEffectEvent(() => tellVisibility(true));
  useEffect(() => {
    if (isSharing) confirmVisible();
  }, [isSharing]);
  // What was held back while the candidate chose a screen
  useEffect(() => check(), [isSharing, isChoosing]);
}
