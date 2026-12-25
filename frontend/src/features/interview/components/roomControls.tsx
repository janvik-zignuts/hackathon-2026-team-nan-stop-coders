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

import { PillButton } from '@/components/pillButton';
import { Button } from '@/components/ui/button';

type RoomControlsProps = {
  isDisabled: boolean;
  isMicrophoneOn: boolean;
  onMicrophone: () => void;
  /** Left out when the camera is not part of the recording. */
  camera?: { isOn: boolean; onToggle: () => void };
  /** Left out when the browser cannot share a screen, such as on a phone. */
  sharing?: { isOn: boolean; onToggle: () => void };
  hasCaptions: boolean;
  onCaptions: () => void;
  isChatOpen: boolean;
  unread: number;
  onChat: () => void;
  onPause: () => void;
  onLeave: () => void;
};

export function RoomControls(props: RoomControlsProps) {
  const { isDisabled, isMicrophoneOn, camera, sharing, unread } = props;
  return (
    <footer className="flex flex-wrap items-center justify-center gap-3 border-t px-5 py-4">
      <PillButton pressed={isMicrophoneOn} disabled={isDisabled} onClick={props.onMicrophone}>
        {isMicrophoneOn ? <MicIcon aria-hidden /> : <MicOffIcon aria-hidden />}
        {isMicrophoneOn ? 'Microphone on' : 'Microphone off'}
      </PillButton>
      {camera && (
        <PillButton pressed={camera.isOn} disabled={isDisabled} onClick={camera.onToggle}>
          {camera.isOn ? <VideoIcon aria-hidden /> : <VideoOffIcon aria-hidden />}
          {camera.isOn ? 'Camera on' : 'Camera off'}
        </PillButton>
      )}
      {sharing && (
        <PillButton pressed={sharing.isOn} disabled={isDisabled} onClick={sharing.onToggle}>
          {sharing.isOn ? <ScreenShareOffIcon aria-hidden /> : <ScreenShareIcon aria-hidden />}
          {sharing.isOn ? 'Stop sharing' : 'Share screen'}
        </PillButton>
      )}
      <PillButton pressed={props.hasCaptions} onClick={props.onCaptions}>
        <CaptionsIcon aria-hidden />
        Captions
      </PillButton>
      <PillButton pressed={props.isChatOpen} onClick={props.onChat}>
        <MessageSquareIcon aria-hidden />
        Chat
        {unread > 0 && (
          <span className="rounded-full bg-sun px-2 text-sm text-sun-foreground">
            {unread} <span className="sr-only">new messages</span>
          </span>
        )}
      </PillButton>
      <PillButton disabled={isDisabled} onClick={props.onPause}>
        <PauseIcon aria-hidden />
        Pause
      </PillButton>
      <Button type="button" variant="outline-destructive" onClick={props.onLeave}>
        <LogOutIcon aria-hidden />
        Leave
      </Button>
    </footer>
  );
}
