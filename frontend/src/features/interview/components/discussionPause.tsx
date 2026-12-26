'use client';

import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogDescription, DialogTitle } from '@/components/ui/dialog';

import type { RoomTime, RoomViewProps } from '../types';
import { PauseTime } from './roomPause';

type DiscussionPauseProps = {
  isOpen: boolean;
  pause: RoomViewProps['pause'];
  time: RoomTime | null;
  isRecording: boolean;
  onLeave: () => void;
};

/** Only the button closes it: the others wait until the candidate really goes on. */
export function DiscussionPause({ isOpen, pause, time, isRecording, onLeave }: DiscussionPauseProps) {
  return (
    <Dialog open={isOpen}>
      <DialogContent showCloseButton={false} className="gap-4 p-6 text-base sm:max-w-md">
        <DialogTitle className="text-2xl leading-tight font-extrabold">The discussion is paused</DialogTitle>
        <DialogDescription className="text-base text-foreground">
          {pause.reason === 'left_page' && 'We paused it because you left this page. '}
          Everyone waits for you. The time has stopped and your microphone is off.
        </DialogDescription>
        <p>
          {time && <PauseTime time={time} />} The call ends when your pause time is used up.
          {isRecording && ' The recording goes on during a pause.'}
        </p>
        <div className="flex flex-wrap gap-3">
          <Button
            type="button"
            size="lg"
            disabled={pause.isBusy}
            focusableWhenDisabled
            aria-busy={pause.isBusy}
            onClick={pause.onResume}
          >
            Go on
          </Button>
          <Button type="button" size="lg" variant="outline" onClick={onLeave}>
            End the call
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
