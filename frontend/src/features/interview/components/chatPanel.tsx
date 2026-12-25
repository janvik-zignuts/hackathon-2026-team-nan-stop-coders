'use client';

import { CircleAlertIcon, CodeIcon, SendIcon, XIcon } from 'lucide-react';
import { useEffect, useRef, useState, type KeyboardEvent } from 'react';

import { PillButton } from '@/components/pillButton';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import { cn } from '@/lib/utils';

import { formatTime } from '../format';
import type { ChatMessage } from '../types';

type ChatPanelProps = {
  messages: ChatMessage[];
  /** Kept outside, so closing the chat or joining again does not lose it. */
  draft: string;
  onDraft: (text: string) => void;
  canSend: boolean;
  /** False when the message is too long. */
  onSend: (text: string, isCode: boolean) => boolean;
  onRetry: (id: string) => void;
  onTyping: (isTyping: boolean) => void;
  onClose: () => void;
};

export function ChatPanel({
  messages,
  draft: text,
  onDraft: setText,
  canSend,
  onSend,
  onRetry,
  onTyping,
  onClose,
}: ChatPanelProps) {
  const [isCode, setIsCode] = useState(false);
  const [isTooLong, setIsTooLong] = useState(false);
  const end = useRef<HTMLLIElement>(null);
  const count = messages.length;

  useEffect(() => end.current?.scrollIntoView({ block: 'nearest' }), [count]);

  const send = () => {
    if (!canSend || !text.trim()) return;
    const wasSent = onSend(isCode ? text : text.trim(), isCode);
    setIsTooLong(!wasSent);
    if (!wasSent) return;
    setText('');
    setIsCode(false);
  };

  const onKeyDown = (event: KeyboardEvent) => {
    // While someone writes with an input method, Enter only confirms a word. In code, it adds a line.
    if (event.key !== 'Enter' || event.shiftKey || event.nativeEvent.isComposing || isCode) return;
    event.preventDefault();
    send();
  };

  return (
    <aside
      aria-label="Chat"
      className="flex min-h-0 flex-col border-t bg-card max-lg:fixed max-lg:inset-0 max-lg:z-40 lg:w-96 lg:border-t-0 lg:border-l"
    >
      <div className="flex items-center justify-between gap-3 px-5 pt-4">
        <h2>Chat</h2>
        <Button type="button" variant="ghost" size="icon" aria-label="Close the chat" onClick={onClose}>
          <XIcon aria-hidden />
        </Button>
      </div>
      <p className="px-5 pb-3 text-sm text-muted-foreground">
        All interviewers see your messages. The hiring team can read them later.
      </p>
      <ol
        aria-live="polite"
        data-lenis-prevent
        className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto border-y px-5 py-4"
      >
        {count === 0 && <li className="text-muted-foreground">No messages yet.</li>}
        {messages.map((message) => (
          <Message key={message.id} message={message} onRetry={onRetry} />
        ))}
        <li ref={end} aria-hidden />
      </ol>
      <form
        className="flex flex-col gap-3 p-5"
        onSubmit={(event) => {
          event.preventDefault();
          send();
        }}
      >
        <label htmlFor="chat-message" className="font-bold">
          Message
        </label>
        <Textarea
          id="chat-message"
          value={text}
          aria-describedby="chat-help"
          aria-invalid={isTooLong}
          spellCheck={!isCode}
          className={cn('max-h-60', isCode && 'font-mono text-sm')}
          onKeyDown={onKeyDown}
          onChange={(event) => {
            setText(event.target.value);
            setIsTooLong(false);
            onTyping(event.target.value.trim() !== '');
          }}
        />
        <p id="chat-help" role={isTooLong ? 'alert' : undefined} className="text-sm text-muted-foreground">
          {isTooLong
            ? 'This message is too long. Send it in two parts.'
            : isCode
              ? 'Enter adds a line. Your code is read, never run.'
              : 'Enter sends. Shift and Enter adds a line.'}
        </p>
        <div className="flex items-center justify-between gap-3">
          <PillButton pressed={isCode} onClick={() => setIsCode(!isCode)}>
            <CodeIcon aria-hidden />
            Code
          </PillButton>
          <Button type="submit" disabled={!canSend || !text.trim()}>
            <SendIcon aria-hidden />
            Send
          </Button>
        </div>
      </form>
    </aside>
  );
}

function Message({ message, onRetry }: { message: ChatMessage; onRetry: (id: string) => void }) {
  const isMine = message.sender === 'candidate';
  return (
    <li className={cn('flex flex-col gap-1', isMine && 'items-end')}>
      <span className="text-sm text-muted-foreground">
        <span className="font-bold">{isMine ? 'You' : message.name}</span>{' '}
        <time dateTime={message.sent_at}>{formatTime(message.sent_at)}</time>
      </span>
      {/* Always plain text: React escapes it, so nothing in a message can run on the page. */}
      {message.is_code ? (
        <pre className="max-w-full overflow-x-auto rounded-lg bg-code px-4 py-3 text-sm text-primary-foreground">
          <code>{message.text}</code>
        </pre>
      ) : (
        <p
          className={cn(
            'max-w-full rounded-lg px-4 py-3 break-words whitespace-pre-wrap',
            isMine ? 'bg-secondary' : 'bg-muted',
          )}
        >
          {message.text}
        </p>
      )}
      {message.status === 'sending' && <span className="text-sm text-muted-foreground">Sending…</span>}
      {message.status === 'failed' && (
        <span role="alert" className="flex items-center gap-2 text-sm text-destructive">
          <CircleAlertIcon aria-hidden className="size-4" />
          Not sent
          <Button type="button" variant="link" size="sm" onClick={() => onRetry(message.id)}>
            Send again
          </Button>
        </span>
      )}
    </li>
  );
}
