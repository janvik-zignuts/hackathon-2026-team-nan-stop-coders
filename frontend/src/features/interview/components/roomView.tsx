'use client';

import {
  useEffect,
  useEffectEvent,
  useRef,
  useState,
  useSyncExternalStore,
  type CSSProperties,
  type RefObject,
} from 'react';

import { ConfirmDialog } from '@/components/confirmDialog';
import { gsap, prefersReducedMotion, useGSAP } from '@/lib/motion/gsap';
import { cn } from '@/lib/utils';

import type { RoomPhase, RoomViewProps } from '../types';
import { ChatPanel } from './chatPanel';
import { RoomCaptions } from './roomCaptions';
import { RoomControls } from './roomControls';
import { RoomHeader } from './roomHeader';
import { RoomNotices } from './roomNotices';
import { RoomPause } from './roomPause';
import { RoomScreenView, RoomSelfView } from './roomSelfView';
import { RoomShareBar } from './roomShareBar';
import { RoomStage } from './roomStage';
import { PHASE_NEWS, RoomStatus } from './roomStatus';

/** From here the chat has a place beside the room. The `lg` classes of the room and the chat go with it. */
const WIDE = '(min-width: 64rem)';
const subscribeToWidth = (onChange: () => void) => {
  const query = window.matchMedia(WIDE);
  query.addEventListener('change', onChange);
  return () => query.removeEventListener('change', onChange);
};
const useIsWide = () =>
  useSyncExternalStore(
    subscribeToWidth,
    () => window.matchMedia(WIDE).matches,
    () => true,
  );

/** Same as `w-102` of the chat. */
const CHAT_WIDTH = '25.5rem';
const NO_QUESTION: RoomPhase[] = ['connecting', 'paused', 'ending'];

/** The interview on screen. Draws its props and keeps only what is open. */
export function RoomView(props: RoomViewProps) {
  const { info, phase, activity, microphone, camera, sharing, chat, pause, question, time, isRecording } = props;
  const isWide = useIsWide();
  const [hasCaptions, setHasCaptions] = useState(false);
  const [chatState, setChatState] = useState<'closed' | 'open' | 'closing'>('closed');
  const [seenMessages, setSeenMessages] = useState(chat.messages.length);
  const [isLeaving, setIsLeaving] = useState(false);
  const [lastPhase, setLastPhase] = useState(phase);
  const room = useRef<HTMLDivElement>(null);
  const chatButton = useRef<HTMLButtonElement>(null);
  const pauseButton = useRef<HTMLButtonElement>(null);
  const resumeButton = useRef<HTMLButtonElement>(null);

  const isPaused = phase === 'paused';
  const isSharing = sharing?.isOn ?? false;
  const isChatOpen = chatState === 'open';
  const isCovered = isChatOpen && !isWide;
  const measure = useGlide(room, isChatOpen);

  // The chat of a phone would hide the button that goes on with the interview.
  if (phase !== lastPhase) {
    setLastPhase(phase);
    if (isPaused && isCovered) {
      setChatState('closed');
      setSeenMessages(chat.messages.length);
    }
  }

  const unread = isChatOpen ? 0 : chat.messages.slice(seenMessages).filter(({ sender }) => sender === 'agent').length;

  const openChat = () => {
    if (isWide) measure();
    setChatState('open');
  };
  const closeChat = () => {
    if (isWide) measure();
    setChatState(prefersReducedMotion() ? 'closed' : 'closing');
    setSeenMessages(chat.messages.length);
  };

  // On a phone the button is unreachable until the page behind the chat is back. A pause takes the focus after this.
  const wasChatOpen = useRef(false);
  useEffect(() => {
    if (wasChatOpen.current && !isChatOpen) chatButton.current?.focus({ preventScroll: true });
    wasChatOpen.current = isChatOpen;
  }, [isChatOpen]);

  const wasPaused = useRef(false);
  const followPause = useEffectEvent(() => {
    if (isLeaving) return;
    if (isPaused) resumeButton.current?.focus();
    // The button that had the focus is gone.
    else if (wasPaused.current && document.activeElement === document.body) pauseButton.current?.focus();
  });
  useEffect(() => {
    followPause();
    wasPaused.current = isPaused;
  }, [isPaused]);

  const isTalking = activity === 'speaking' && (phase === 'live' || phase === 'ending');
  const side = { '--room-side': isChatOpen && isWide ? CHAT_WIDTH : '0px' } as CSSProperties;

  return (
    <div ref={room} className="flex h-dvh flex-col overflow-hidden" style={side}>
      <RoomHeader info={info} isRecording={isRecording} time={time} inert={isCovered} />
      {sharing?.isOn && <RoomShareBar sharing={sharing} inert={isCovered} />}
      <div
        className={cn(
          'relative flex min-h-0 flex-1 flex-col overflow-hidden transition-colors duration-450 motion-reduce:transition-none',
          isTalking ? 'bg-primary text-primary-foreground' : 'bg-muted text-foreground',
          isPaused && 'bg-sun-soft text-sun-foreground',
        )}
      >
        <main inert={isCovered} className="flex min-h-0 flex-1 flex-col">
          <h1 className="sr-only">Interview for {info.job_title}</h1>
          <p role="status" className="sr-only">
            {PHASE_NEWS[phase]}
          </p>
          <p role="status" className="sr-only">
            {isSharing && 'You are sharing your screen.'}
          </p>
          <p role="status" id="room-unread" className="sr-only">
            {unread > 0 && `${unread} new ${unread === 1 ? 'message' : 'messages'} in the chat`}
          </p>
          <div data-lenis-prevent className="min-h-0 flex-1 overflow-x-hidden overflow-y-auto">
            {/* The chat lies over the free part at the side, so the colours of the room never stop short of it. */}
            <div className="@container mr-(--room-side) flex min-h-full flex-col">
              <RoomNotices notices={props.notices} />
              <div className="relative">
                <div
                  data-glide
                  className={cn(
                    'mx-auto flex min-h-28 w-full max-w-230 flex-col justify-center gap-1.5 px-5 pt-4.5 pb-2 @3xl:min-h-37.5 @3xl:px-6 @3xl:pt-7 @3xl:text-center',
                    camera && 'pr-29',
                    (camera || isSharing) && '@3xl:px-60',
                  )}
                >
                  {isPaused ? (
                    <RoomPause pause={pause} time={time} isRecording={isRecording} resumeRef={resumeButton} />
                  ) : (
                    <RoomStatus
                      info={info}
                      phase={phase}
                      leadName={props.leadName}
                      activity={activity}
                      isMicrophoneOn={microphone.isOn}
                      hasUnread={unread > 0}
                    />
                  )}
                </div>
                {sharing?.isOn && sharing.track && <RoomScreenView track={sharing.track} />}
                {camera && <RoomSelfView track={camera.isOn ? camera.track : null} isMicrophoneOn={microphone.isOn} />}
              </div>
              {question && !NO_QUESTION.includes(phase) && (
                <div data-glide className="mx-auto w-full max-w-230 px-4 pt-2">
                  <section
                    key={question.number}
                    aria-label="Current question"
                    tabIndex={0}
                    data-lenis-prevent
                    className="max-h-40 overflow-y-auto rounded-lg bg-background px-4 py-3 text-foreground focus-visible:outline-current motion-safe:animate-room-pop"
                  >
                    {/* No total: follow-up questions change it. */}
                    <p className="text-sm font-bold text-muted-foreground">
                      Question {question.number}
                      {question.is_practical && ', practical task'}
                    </p>
                    <p className="wrap-anywhere whitespace-pre-wrap @3xl:text-lg">{question.text}</p>
                  </section>
                </div>
              )}
              <RoomStage
                interviewers={info.interviewers}
                phase={phase}
                leadName={props.leadName}
                activity={activity}
                readVoiceLevel={props.readVoiceLevel}
                isMicrophoneOn={microphone.isOn}
                isCovered={isCovered}
              />
            </div>
          </div>
          {hasCaptions && (
            <RoomCaptions captions={props.captions} interviewers={info.interviewers} firstName={info.first_name} />
          )}
        </main>
        {chatState !== 'closed' && (
          <ChatPanel
            chat={chat}
            interviewers={info.interviewers}
            isOpen={isChatOpen}
            isModal={!isWide}
            onClose={closeChat}
            onClosed={() => setChatState('closed')}
          />
        )}
      </div>
      <RoomControls
        phase={phase}
        microphone={microphone}
        camera={camera}
        sharing={sharing}
        hasCaptions={hasCaptions}
        onCaptions={() => setHasCaptions(!hasCaptions)}
        isChatOpen={isChatOpen}
        unread={unread}
        onChat={isChatOpen ? closeChat : openChat}
        chatRef={chatButton}
        pause={pause}
        pauseRef={pauseButton}
        onLeave={() => setIsLeaving(true)}
        inert={isCovered}
      />
      <ConfirmDialog
        open={isLeaving && !props.isLocked}
        onOpenChange={setIsLeaving}
        title="End the interview?"
        description="Your answers so far are handed in, and you cannot come back. If you only need a moment, use Pause."
        cancelLabel="Stay"
        confirmLabel="End the interview"
        onConfirm={() => {
          setIsLeaving(false);
          props.onLeave();
        }}
      />
    </div>
  );
}

/**
 * Glides everything marked `data-glide` to its new place when the chat opens or closes. Call the returned function
 * just before. `useFlip` would also animate widths, which makes the browser lay out the room on every frame.
 */
function useGlide(scope: RefObject<HTMLElement | null>, isChatOpen: boolean) {
  const before = useRef<Map<Element, DOMRect> | null>(null);

  useGSAP(
    () => {
      const places = before.current;
      before.current = null;
      places?.forEach((from, element) => {
        gsap.killTweensOf(element);
        gsap.set(element, { clearProps: 'transform' });
        const to = element.getBoundingClientRect();
        gsap.from(element, {
          x: from.left + from.width / 2 - to.left - to.width / 2,
          y: from.top - to.top,
          duration: 0.25,
          ease: 'power2.out',
          clearProps: 'transform',
        });
      });
    },
    { dependencies: [isChatOpen] },
  );

  return () => {
    const elements = prefersReducedMotion() ? [] : (scope.current?.querySelectorAll('[data-glide]') ?? []);
    before.current = new Map([...elements].map((element) => [element, element.getBoundingClientRect()]));
  };
}
