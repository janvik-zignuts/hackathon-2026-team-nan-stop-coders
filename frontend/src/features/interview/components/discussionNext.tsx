'use client';

import { MicIcon, MicOffIcon } from 'lucide-react';
import { useEffect, useEffectEvent } from 'react';

import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogDescription, DialogTitle } from '@/components/ui/dialog';
import { cn } from '@/lib/utils';

import type { InterviewInfo } from '../types';
import { InterviewerFace } from './interviewArt';

/** The first interviewer already speaks then, so the dialog does not stay in the way. */
const CLOSES_AFTER_MS = 8000;

type DiscussionNextProps = {
  info: Pick<InterviewInfo, 'first_name' | 'interviewers'>;
  isOpen: boolean;
  /** The interviewers have taken over. */
  hasStarted: boolean;
  isMicrophoneOn: boolean;
  onClose: () => void;
};

/** Between the discussion and the interview. The call goes on behind it, with the same connection and microphone. */
export function DiscussionNext({ info, isOpen, hasStarted, isMicrophoneOn, onClose }: DiscussionNextProps) {
  const close = useEffectEvent(onClose);
  useEffect(() => {
    if (!isOpen || !hasStarted) return;
    const timer = setTimeout(close, CLOSES_AFTER_MS);
    return () => clearTimeout(timer);
  }, [isOpen, hasStarted]);

  const names = new Intl.ListFormat('en-GB').format(info.interviewers.map(({ name }) => name));
  return (
    <Dialog open={isOpen} onOpenChange={(open) => !open && onClose()}>
      <DialogContent
        showCloseButton={false}
        className="max-h-[calc(100dvh-2rem)] justify-items-center gap-5 overflow-y-auto p-6 text-center text-base sm:max-w-150 sm:p-8"
      >
        <div className="flex flex-wrap justify-center gap-3">
          {info.interviewers.map(({ name, role }) => (
            <InterviewerFace key={name} role={role} className="size-16 sm:size-22" />
          ))}
        </div>
        <div className="space-y-2">
          <DialogTitle className="text-2xl leading-tight font-extrabold text-balance sm:text-3xl">
            Good discussion, {info.first_name}. The interview starts now
          </DialogTitle>
          <DialogDescription className="text-lg text-foreground">
            {names} {info.interviewers.length === 1 ? 'asks' : 'ask'} the questions. You stay in the same call.
          </DialogDescription>
        </div>
        <p
          className={cn(
            'flex min-h-11 items-center gap-2 rounded-full px-5 font-bold [&_svg]:size-5',
            isMicrophoneOn ? 'bg-secondary text-secondary-foreground' : 'bg-danger text-danger-foreground',
          )}
        >
          {isMicrophoneOn ? <MicIcon aria-hidden /> : <MicOffIcon aria-hidden />}
          {isMicrophoneOn ? 'Your mic stays on' : 'Your mic is off'}
        </p>
        <Button type="button" size="lg" onClick={onClose}>
          Go to the interview
        </Button>
      </DialogContent>
    </Dialog>
  );
}
