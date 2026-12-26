'use client';

import { AppWindowIcon, MaximizeIcon, WifiIcon } from 'lucide-react';

import { Modal, ModalCancel, ModalFooter } from '@/components/modal';
import { Button } from '@/components/ui/button';

import { LobbyList } from './lobbyList';

const POINTS = [
  { icon: MaximizeIcon, text: 'Stay in full screen until the end.' },
  { icon: AppWindowIcon, text: 'Do not open another tab or window. The second time, the interview ends.' },
  { icon: WifiIcon, text: 'If your connection drops, open the same link again. You go on where you stopped.' },
];

type StartDialogProps = {
  isOpen: boolean;
  onOpenChange: (isOpen: boolean) => void;
  /** Called from the click, because browsers open full screen only then. */
  onStart: () => void;
};

/** Says that the page fills the screen, before it does. */
export function StartDialog({ isOpen, onOpenChange, onStart }: StartDialogProps) {
  return (
    <Modal
      open={isOpen}
      onOpenChange={onOpenChange}
      isCentered
      icon={<MaximizeIcon />}
      title="Get ready for your interview"
      description="It opens in full screen, so nothing distracts you."
    >
      <div className="mb-6 rounded-lg bg-muted p-4">
        <LobbyList items={POINTS} />
      </div>
      <ModalFooter>
        <ModalCancel>Not yet</ModalCancel>
        <Button type="button" onClick={onStart}>
          <MaximizeIcon aria-hidden />
          Go to full screen
        </Button>
      </ModalFooter>
    </Modal>
  );
}
