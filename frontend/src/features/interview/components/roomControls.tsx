'use client';

import {
  CaptionsIcon,
  LogOutIcon,
  MessageSquareIcon,
  MicIcon,
  MicOffIcon,
  PauseIcon,
  ScreenShareIcon,
  ScreenShareOffIcon,
  VideoIcon,
  VideoOffIcon,
} from 'lucide-react';
import type { ComponentProps, Ref } from 'react';

import { Button } from '@/components/ui/button';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import { cn } from '@/lib/utils';

import type { RoomPhase, RoomToggle, RoomViewProps } from '../types';

const NO_DEVICES: RoomPhase[] = ['connecting', 'reconnecting', 'paused', 'ending'];

type RoomControlsProps = {
  phase: RoomPhase;
  microphone: RoomToggle;
  camera?: RoomToggle;
  sharing?: RoomToggle;
  hasCaptions: boolean;
  onCaptions: () => void;
  isChatOpen: boolean;
  unread: number;
  onChat: () => void;
  chatRef: Ref<HTMLButtonElement>;
  pause: RoomViewProps['pause'];
  pauseRef: Ref<HTMLButtonElement>;
  onLeave: () => void;
  /** Off while the chat covers the page. */
  inert: boolean;
};

export function RoomControls({
  phase,
  microphone,
  camera,
  sharing,
  hasCaptions,
  onCaptions,
  isChatOpen,
  unread,
  onChat,
  chatRef,
  pause,
  pauseRef,
  onLeave,
  inert,
}: RoomControlsProps) {
  const isOff = NO_DEVICES.includes(phase);
  return (
    <footer
      inert={inert}
      className="grid shrink-0 items-center border-t bg-background pt-3 pr-[max(0.75rem,env(safe-area-inset-right))] pb-[max(0.75rem,env(safe-area-inset-bottom))] pl-[max(0.75rem,env(safe-area-inset-left))] lg:grid-cols-[1fr_auto_1fr] lg:px-6 lg:pt-4 lg:pb-[max(1rem,env(safe-area-inset-bottom))] short:pt-2 short:pb-[max(0.5rem,env(safe-area-inset-bottom))]"
    >
      <div
        role="group"
        aria-label="Call controls"
        className="flex flex-wrap items-center justify-center gap-1 min-[24rem]:gap-2 sm:gap-3 lg:contents"
      >
        <div className="contents lg:col-start-2 lg:flex lg:gap-3">
          <RoundButton
            label="Microphone"
            tip={microphone.isOn ? 'Turn off your microphone' : 'Turn on your microphone'}
            tone={microphone.isOn ? 'on' : 'muted'}
            aria-pressed={microphone.isOn}
            isUnavailable={isOff || microphone.isBusy}
            onClick={microphone.onToggle}
          >
            {microphone.isOn ? <MicIcon aria-hidden /> : <MicOffIcon aria-hidden />}
          </RoundButton>
          {camera && (
            <RoundButton
              label="Camera"
              tip={camera.isOn ? 'Turn off your camera' : 'Turn on your camera'}
              tone={camera.isOn ? 'on' : 'muted'}
              aria-pressed={camera.isOn}
              isUnavailable={isOff || camera.isBusy}
              onClick={camera.onToggle}
            >
              {camera.isOn ? <VideoIcon aria-hidden /> : <VideoOffIcon aria-hidden />}
            </RoundButton>
          )}
          {sharing && (
            <RoundButton
              label="Share screen"
              tip={sharing.isOn ? 'Stop sharing' : 'Share your screen'}
              tone={sharing.isOn ? 'on' : 'off'}
              aria-pressed={sharing.isOn}
              isUnavailable={isOff || sharing.isBusy}
              onClick={sharing.onToggle}
            >
              {sharing.isOn ? <ScreenShareOffIcon aria-hidden /> : <ScreenShareIcon aria-hidden />}
            </RoundButton>
          )}
          <RoundButton
            label="Captions"
            tip={hasCaptions ? 'Turn off captions' : 'Turn on captions'}
            tone={hasCaptions ? 'on' : 'off'}
            aria-pressed={hasCaptions}
            onClick={onCaptions}
          >
            <CaptionsIcon aria-hidden />
          </RoundButton>
          <RoundButton
            ref={chatRef}
            label="Chat"
            tip={isChatOpen ? 'Close the chat' : 'Open the chat'}
            tone={isChatOpen ? 'on' : 'off'}
            aria-expanded={isChatOpen}
            aria-describedby={unread > 0 ? 'room-unread' : undefined}
            onClick={onChat}
          >
            <MessageSquareIcon aria-hidden />
            {unread > 0 && (
              <span
                key={unread}
                aria-hidden
                className="absolute -top-1 -right-1 min-w-5.5 rounded-full border-2 border-background bg-destructive px-1 text-sm leading-5 font-bold text-destructive-foreground tabular-nums motion-safe:animate-room-pop"
              >
                {unread}
              </span>
            )}
          </RoundButton>
          <RoundButton
            ref={pauseRef}
            label="Pause"
            tip={pause.canPause ? 'Pause the interview' : 'You cannot pause now'}
            tone="off"
            isUnavailable={phase !== 'live' || !pause.canPause || pause.isBusy}
            aria-busy={pause.isBusy}
            onClick={pause.onPause}
          >
            <PauseIcon aria-hidden />
          </RoundButton>
        </div>
        <Button
          type="button"
          variant="destructive"
          disabled={phase === 'ending'}
          className="max-sm:size-11 max-sm:p-0 lg:col-start-3 lg:justify-self-end"
          onClick={onLeave}
        >
          <LogOutIcon aria-hidden />
          <span className="max-sm:sr-only">Leave</span>
        </Button>
      </div>
    </footer>
  );
}

type RoundButtonProps = Omit<ComponentProps<'button'>, 'aria-label'> & {
  /** Stays the same: `aria-pressed` or `aria-expanded` tells the state. */
  label: string;
  tip: string;
  tone: 'on' | 'off' | 'muted';
  /** Keeps the focus and the tooltip, which a disabled button would lose. */
  isUnavailable?: boolean;
};

function RoundButton({ label, tip, tone, isUnavailable = false, onClick, ...props }: RoundButtonProps) {
  return (
    <Tooltip>
      <TooltipTrigger
        render={
          <button
            type="button"
            aria-label={label}
            aria-disabled={isUnavailable || undefined}
            className={cn(
              'relative grid size-11 shrink-0 place-items-center rounded-full border transition-colors sm:size-13 short:size-11 [&_svg]:size-6',
              tone === 'on' && 'border-primary bg-primary text-primary-foreground hover:bg-primary-hover',
              tone === 'off' && 'border-input bg-background hover:bg-muted',
              tone === 'muted' && 'border-danger-foreground bg-danger text-danger-foreground',
              isUnavailable &&
                'cursor-not-allowed! border-disabled-border bg-disabled text-disabled-foreground hover:bg-disabled',
            )}
            onClick={isUnavailable ? undefined : onClick}
            {...props}
          />
        }
      />
      <TooltipContent sideOffset={8} className="text-sm">
        {tip}
      </TooltipContent>
    </Tooltip>
  );
}
