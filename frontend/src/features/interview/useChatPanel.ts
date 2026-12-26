import { useEffect, useRef, useState } from 'react';

import { prefersReducedMotion } from '@/lib/motion/gsap';

import type { ChatMessage } from './types';

type ChatPanelOptions = {
  messages: ChatMessage[];
  /** The chat closes when this becomes true, because it would hide what the candidate needs now. */
  mustClose: boolean;
};

/** Whether the chat is open, what was not read yet, and the focus when it closes. */
export function useChatPanel({ messages, mustClose }: ChatPanelOptions) {
  const [state, setState] = useState<'closed' | 'open' | 'closing'>('closed');
  const [seen, setSeen] = useState(messages.length);
  const [lastMustClose, setLastMustClose] = useState(mustClose);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const isOpen = state === 'open';

  if (mustClose !== lastMustClose) {
    setLastMustClose(mustClose);
    if (mustClose && isOpen) {
      setState('closed');
      setSeen(messages.length);
    }
  }

  // On a phone the button is unreachable until the page behind the chat is back. A pause takes the focus after this.
  const wasOpen = useRef(false);
  useEffect(() => {
    if (wasOpen.current && !isOpen) buttonRef.current?.focus({ preventScroll: true });
    wasOpen.current = isOpen;
  }, [isOpen]);

  return {
    isOpen,
    /** Also while it slides out. */
    isShown: state !== 'closed',
    unread: isOpen ? 0 : messages.slice(seen).filter(({ sender }) => sender === 'agent').length,
    buttonRef,
    open: () => setState('open'),
    close: () => {
      setState(prefersReducedMotion() ? 'closed' : 'closing');
      setSeen(messages.length);
    },
    /** It has slid out. */
    remove: () => setState('closed'),
  };
}
