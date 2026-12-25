import { useCallback, useEffect, useEffectEvent, useRef } from 'react';

import { ApiError } from '@/lib/api/errors';

import { useSaveBrowserEvents } from './api/hooks/useSaveBrowserEvents';
import type { BrowserEvent, BrowserEventKind } from './types';

const SEND_EVERY_MS = 3000;
const MAX_PER_REQUEST = 20;
/** During a long loss of the connection. The oldest go first. */
const MAX_WAITING = 200;

/** The server read the notes and does not want them, so sending them again cannot help. */
const isRefused = (error: unknown) =>
  error instanceof ApiError && error.status >= 400 && error.status < 500 && ![408, 429].includes(error.status);

/**
 * Collects what the page notices and sends it in small groups. What could not be sent, such as a lost connection,
 * goes with the next group. The page never sees the whole computer, and these notes never change a score.
 */
export function useBrowserEvents() {
  const { mutateAsync } = useSaveBrowserEvents();
  const waiting = useRef<BrowserEvent[]>([]);
  const isSending = useRef(false);

  // Stable, because effects use it.
  const note = useCallback((kind: BrowserEventKind, details: { seconds?: number; isSharing?: boolean } = {}) => {
    const event = {
      id: crypto.randomUUID(),
      kind,
      at: new Date().toISOString(),
      seconds: details.seconds ?? null,
      is_sharing: details.isSharing ?? false,
    };
    waiting.current = [...waiting.current, event].slice(-MAX_WAITING);
  }, []);

  const flush = useEffectEvent(async () => {
    if (isSending.current || waiting.current.length === 0) return;
    const batch = waiting.current.slice(0, MAX_PER_REQUEST);
    const drop = () => {
      waiting.current = waiting.current.filter((event) => !batch.includes(event));
    };
    isSending.current = true;
    try {
      await mutateAsync(batch);
      drop();
    } catch (error) {
      if (isRefused(error)) drop();
    }
    isSending.current = false;
  });

  useEffect(() => {
    const send = () => void flush();
    // After the other listeners, so what they note goes along.
    const onChange = () => {
      if (document.hidden) setTimeout(send);
    };
    const timer = setInterval(send, SEND_EVERY_MS);
    window.addEventListener('pagehide', send);
    document.addEventListener('visibilitychange', onChange);
    return () => {
      clearInterval(timer);
      window.removeEventListener('pagehide', send);
      document.removeEventListener('visibilitychange', onChange);
      send();
    };
  }, []);

  return note;
}

export type Note = ReturnType<typeof useBrowserEvents>;
