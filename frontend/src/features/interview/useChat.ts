import { useCallback, useState } from 'react';

import type { ChatMessage, SavedChatMessage } from './types';

export type Chat = ReturnType<typeof useChat>;

/** The chat on this page. It outlives a connection, so joining again loses no message that was not sent. */
export function useChat(history: SavedChatMessage[]) {
  const [own, setOwn] = useState<ChatMessage[]>([]);
  const saved = new Set(history.map(({ id }) => id));

  const add = useCallback(
    (message: ChatMessage) =>
      setOwn((earlier) => (earlier.some(({ id }) => id === message.id) ? earlier : [...earlier, message])),
    [],
  );
  /** With `from`, only a message in that state changes. */
  const setStatus = useCallback(
    (id: string, status: ChatMessage['status'], from?: ChatMessage['status']) =>
      setOwn((earlier) =>
        earlier.map((item) => (item.id === id && (!from || item.status === from) ? { ...item, status } : item)),
      ),
    [],
  );

  return {
    messages: [
      ...history.map((message): ChatMessage => ({ ...message, status: 'sent' })),
      ...own.filter(({ id }) => !saved.has(id)),
    ],
    add,
    setStatus,
  };
}
