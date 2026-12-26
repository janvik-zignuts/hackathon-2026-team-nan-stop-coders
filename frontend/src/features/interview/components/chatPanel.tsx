'use client';

import { CircleAlertIcon, SendIcon, XIcon } from 'lucide-react';
import {
  useEffect,
  useEffectEvent,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
  type SyntheticEvent,
} from 'react';

import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import { notify } from '@/lib/notify';
import { cn } from '@/lib/utils';

import { formatTime } from '../format';
import type { ChatMessage, RoomChat } from '../types';
import { RoomLog } from './roomLog';

type ChatPanelProps = {
  chat: RoomChat;
  /** The small picture beside a message that is not from the candidate. */
  renderFace: (name: string) => ReactNode;
  /** The first line, which says who reads the messages. */
  intro: string;
  /** Of the field. */
  label?: string;
  /** False while it slides out. */
  isOpen: boolean;
  /** Covers the whole page, on a phone. */
  isModal: boolean;
  onClose: () => void;
  /** It has slid out and can be removed. */
  onClosed: () => void;
};

export function ChatPanel(props: ChatPanelProps) {
  const { chat, renderFace, intro, label = 'Message', isOpen, isModal, onClose, onClosed } = props;
  const { messages, draft: text, onDraft: setText, canSend } = chat;
  const [isTooLong, setIsTooLong] = useState(false);
  // Only what arrives while the chat is open pops in.
  const [earlier] = useState(() => new Set(messages.map(({ id }) => id)));
  const panel = useRef<HTMLDivElement>(null);
  const title = useRef<HTMLHeadingElement>(null);
  const field = useRef<HTMLTextAreaElement>(null);
  const last = messages.at(-1);

  // On a phone the field would open the keyboard over the messages.
  // Without `preventScroll` the browser moves the page to the panel that is still sliding in.
  const takeFocus = useEffectEvent(() => (isModal ? title : field).current?.focus({ preventScroll: true }));
  useEffect(() => {
    if (isOpen) takeFocus();
  }, [isOpen]);

  // An iPhone does not make the page smaller for its keyboard, only the visible part of it.
  useEffect(() => {
    const view = window.visualViewport;
    if (!isModal || !view) return;
    const fit = () => {
      if (view.scale > 1.01) return;
      panel.current?.style.setProperty('--chat-top', `${view.offsetTop}px`);
      panel.current?.style.setProperty('--chat-height', `${view.height}px`);
    };
    fit();
    view.addEventListener('resize', fit);
    view.addEventListener('scroll', fit);
    return () => {
      view.removeEventListener('resize', fit);
      view.removeEventListener('scroll', fit);
    };
  }, [isModal]);

  const send = () => {
    if (!canSend || !text.trim()) return;
    const wasSent = chat.onSend(text.trim());
    setIsTooLong(!wasSent);
    if (!wasSent) return;
    setText('');
  };

  /** Answers are typed or spoken, the same as in a campaign's test and interview. */
  const refusePaste = (event: SyntheticEvent) => {
    event.preventDefault();
    notify.warning('You cannot paste here. Please type your answer.', 'paste-off');
    if (event.type === 'paste') chat.onPasteRefused();
  };

  const onKeyDown = (event: KeyboardEvent) => {
    // While someone writes with an input method, Enter only confirms a word.
    if (event.key !== 'Enter' || event.shiftKey || event.nativeEvent.isComposing) return;
    event.preventDefault();
    send();
  };

  return (
    <div
      ref={panel}
      role={isModal ? 'dialog' : 'complementary'}
      aria-modal={isModal || undefined}
      aria-labelledby="chat-title"
      inert={!isOpen}
      onKeyDown={(event) => {
        if (event.key === 'Escape' && !event.nativeEvent.isComposing) onClose();
      }}
      onAnimationEnd={(event) => {
        if (event.target === event.currentTarget && !isOpen) onClosed();
      }}
      className={cn(
        'z-40 flex flex-col bg-card text-card-foreground max-lg:fixed max-lg:inset-x-0 max-lg:top-(--chat-top,0px) max-lg:h-(--chat-height,100dvh) max-lg:pt-[env(safe-area-inset-top)] lg:absolute lg:inset-y-0 lg:right-0 lg:w-102 lg:border-l',
        isOpen ? 'motion-safe:animate-room-panel-in' : 'motion-safe:animate-room-panel-out',
      )}
    >
      <div className="flex shrink-0 items-center justify-between gap-3 border-b py-2 pr-3 pl-5 lg:py-3 lg:pl-6">
        <h2 ref={title} id="chat-title" tabIndex={-1} className="outline-none">
          Chat
        </h2>
        <Button type="button" variant="ghost" size="icon" aria-label="Close the chat" onClick={onClose}>
          <XIcon aria-hidden />
        </Button>
      </div>
      <RoomLog
        aria-live="polite"
        aria-label="Messages"
        tail={last?.id ?? ''}
        mustFollow={last?.sender === 'candidate'}
        className="flex min-h-0 flex-1 flex-col gap-4.5 overflow-y-auto px-5 py-4 -outline-offset-2 lg:px-6 lg:py-5"
      >
        <li className="text-sm text-muted-foreground">{intro}</li>
        {messages.length === 0 && <li className="text-muted-foreground">No messages yet.</li>}
        {messages.map((message) => (
          <Message
            key={message.id}
            message={message}
            renderFace={renderFace}
            isNew={!earlier.has(message.id)}
            onRetry={chat.onRetry}
          />
        ))}
      </RoomLog>
      <form
        className="flex shrink-0 flex-col gap-1.5 border-t px-5 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] lg:px-6 lg:py-4"
        onSubmit={(event) => {
          event.preventDefault();
          send();
        }}
      >
        <label htmlFor="chat-message" className="font-bold short:sr-only">
          {label}
        </label>
        <Textarea
          ref={field}
          id="chat-message"
          value={text}
          aria-describedby="chat-help"
          aria-invalid={isTooLong}
          // Never below 16px: an iPhone zooms in on smaller fields.
          className="max-h-32 min-h-15 lg:max-h-60 lg:min-h-24 short:max-h-15"
          onKeyDown={onKeyDown}
          onPaste={refusePaste}
          onDrop={refusePaste}
          onChange={(event) => {
            setText(event.target.value);
            setIsTooLong(false);
            chat.onTyping(event.target.value.trim() !== '');
          }}
        />
        <p
          id="chat-help"
          role={isTooLong ? 'alert' : undefined}
          className={cn('text-sm', isTooLong ? 'text-destructive' : 'text-muted-foreground short:sr-only')}
        >
          {isTooLong
            ? 'This message is too long. Send it in two parts.'
            : !canSend
              ? 'You can send messages when your interviewers are here.'
              : 'Enter sends. Shift and Enter adds a line. You cannot paste here.'}
        </p>
        <Button type="submit" disabled={!canSend || !text.trim()} className="mt-1 self-end">
          <SendIcon aria-hidden />
          Send
        </Button>
      </form>
    </div>
  );
}

type MessageProps = {
  message: ChatMessage;
  renderFace: ChatPanelProps['renderFace'];
  isNew: boolean;
  onRetry: (id: string) => void;
};

function Message({ message, renderFace, isNew, onRetry }: MessageProps) {
  const isMine = message.sender === 'candidate';
  return (
    <li className={cn('flex gap-2.5', isMine && 'justify-end', isNew && 'motion-safe:animate-room-pop')}>
      {!isMine && renderFace(message.name)}
      <div className={cn('flex max-w-full min-w-0 flex-col gap-1', isMine ? 'items-end' : 'items-start')}>
        <span className="text-sm text-muted-foreground">
          <span className="font-bold text-foreground">{isMine ? 'You' : message.name}</span>{' '}
          <time dateTime={message.sent_at}>{formatTime(message.sent_at)}</time>
        </span>
        {/* Always plain text: React escapes it, so nothing in a message can run on the page. */}
        {message.is_code ? (
          <pre
            tabIndex={0}
            className="max-w-full overflow-x-auto rounded-lg bg-code px-3.5 py-2.5 text-sm text-primary-foreground"
          >
            <code>{message.text}</code>
          </pre>
        ) : (
          <p
            className={cn(
              'max-w-full rounded-lg px-3.5 py-2.5 wrap-anywhere whitespace-pre-wrap',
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
            <Button type="button" variant="link" className="px-2 text-sm" onClick={() => onRetry(message.id)}>
              Send again
            </Button>
          </span>
        )}
      </div>
    </li>
  );
}
