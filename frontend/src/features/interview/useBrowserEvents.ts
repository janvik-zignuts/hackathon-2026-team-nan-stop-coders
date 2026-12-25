import { useCallback, useEffect, useEffectEvent, useRef } from 'react';

import { useSaveBrowserEvents } from './api/hooks/useSaveBrowserEvents';
import type { BrowserEvent, BrowserEventKind } from './types';

const SEND_EVERY_MS = 3000;
const MAX_PER_REQUEST = 20;

/**
 * Collects what the page notices and sends it in small groups. What could not be sent, such as a lost connection,
 * goes with the next group. The page never sees the whole computer, and these notes never change a score.
 */
export function useBrowserEvents() {
  const { mutate } = useSaveBrowserEvents();
  const waiting = useRef<BrowserEvent[]>([]);
  const isSending = useRef(false);

  const note = useCallback((kind: BrowserEventKind, details: { seconds?: number; isSharing?: boolean } = {}) => {
    waiting.current.push({
      id: crypto.randomUUID(),
      kind,
      at: new Date().toISOString(),
      seconds: details.seconds ?? null,
      is_sharing: details.isSharing ?? false,
    });
  }, []);

  const flush = useEffectEvent(() => {
    if (isSending.current || waiting.current.length === 0) return;
    const batch = waiting.current.slice(0, MAX_PER_REQUEST);
    isSending.current = true;
    mutate(batch, {
      onSuccess: () => {
        waiting.current = waiting.current.slice(batch.length);
      },
      onSettled: () => {
        isSending.current = false;
      },
    });
  });

  useEffect(() => {
    const timer = setInterval(flush, SEND_EVERY_MS);
    return () => {
      clearInterval(timer);
      flush();
    };
  }, []);

  return note;
}
