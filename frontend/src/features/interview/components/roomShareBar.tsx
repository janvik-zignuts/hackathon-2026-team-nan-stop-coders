import { Button } from '@/components/ui/button';

import type { RoomToggle } from '../types';

export function RoomShareBar({ sharing, inert }: { sharing: RoomToggle; inert: boolean }) {
  return (
    <div inert={inert} className="shrink-0 overflow-hidden">
      <div className="flex flex-wrap items-center justify-center gap-x-5 gap-y-2 bg-sun-soft px-6 py-2.5 text-sun-foreground motion-safe:animate-room-bar short:py-1">
        <strong>You are sharing your screen</strong>
        <Button
          type="button"
          variant="outline"
          disabled={sharing.isBusy}
          className="text-foreground"
          onClick={sharing.onToggle}
        >
          Stop sharing
        </Button>
      </div>
    </div>
  );
}
