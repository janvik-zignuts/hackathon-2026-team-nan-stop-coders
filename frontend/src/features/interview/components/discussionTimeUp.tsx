'use client';

import { ClockIcon, LoaderCircleIcon } from 'lucide-react';

import { Modal } from '@/components/modal';
import { Button } from '@/components/ui/button';

import type { InterviewInfo } from '../types';

type DiscussionTimeUpProps = {
  info: Pick<InterviewInfo, 'first_name' | 'company'>;
  isOpen: boolean;
  isMicrophoneOn: boolean;
  /** The call could not be closed, so it is still open. */
  hasFailed: boolean;
  onRetry: () => void;
};

/** The time of the discussion is over. Nobody can close this: the page leaves the call by itself. */
export function DiscussionTimeUp({ info, isOpen, isMicrophoneOn, hasFailed, onRetry }: DiscussionTimeUpProps) {
  return (
    <Modal
      open={isOpen}
      isCentered
      showCloseButton={false}
      icon={<ClockIcon />}
      title="Your time is finished"
      description={`Thank you, ${info.first_name}. The discussion is over. The HR team at ${info.company} will get back to you.`}
    >
      {hasFailed ? (
        <div role="alert" className="flex flex-col items-center gap-3 text-center">
          <p>We could not close the call. Check your connection and try again.</p>
          <Button type="button" onClick={onRetry}>
            Try again
          </Button>
        </div>
      ) : (
        <div className="flex flex-col items-center gap-1 text-center">
          <p role="status" className="flex items-center gap-2 font-bold">
            <LoaderCircleIcon aria-hidden className="size-5 animate-spin motion-reduce:animate-none" />
            Closing the call…
          </p>
          <p>This takes a few seconds.{isMicrophoneOn && ' Your microphone stays on until then.'}</p>
        </div>
      )}
    </Modal>
  );
}
