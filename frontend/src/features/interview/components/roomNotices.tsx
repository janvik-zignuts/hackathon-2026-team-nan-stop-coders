import { CircleAlertIcon, TriangleAlertIcon } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

import type { RoomNotice } from '../types';

export function RoomNotices({ notices }: { notices: RoomNotice[] }) {
  if (notices.length === 0) return null;
  return (
    <ul aria-label="Problems" data-glide className="mx-auto flex w-full max-w-230 flex-col gap-2 px-4 pt-4">
      {notices.map(({ id, tone, text, steps, action }) => {
        const isDanger = tone === 'danger';
        const Icon = isDanger ? CircleAlertIcon : TriangleAlertIcon;
        return (
          <li key={id} className="motion-safe:animate-room-pop">
            <div
              role={isDanger ? 'alert' : 'status'}
              className={cn(
                'flex flex-wrap items-center gap-x-4 gap-y-2 rounded-lg px-4 py-3',
                isDanger ? 'bg-danger text-danger-foreground' : 'bg-warning text-warning-foreground',
              )}
            >
              <Icon aria-hidden className="size-5 shrink-0" />
              <div className="min-w-0 flex-1 basis-48">
                <p className="font-bold">{text}</p>
                {steps && steps.length > 0 && (
                  <ol className="mt-1 list-decimal pl-5">
                    {steps.map((step) => (
                      <li key={step}>{step}</li>
                    ))}
                  </ol>
                )}
              </div>
              {action && (
                <Button type="button" disabled={action.isBusy} aria-busy={action.isBusy} onClick={action.onClick}>
                  {action.label}
                </Button>
              )}
            </div>
          </li>
        );
      })}
    </ul>
  );
}
