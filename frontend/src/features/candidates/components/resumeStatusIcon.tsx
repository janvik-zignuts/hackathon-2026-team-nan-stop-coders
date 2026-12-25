import { CheckIcon, PencilLineIcon, UploadIcon, UserCheckIcon, XIcon, type LucideIcon } from 'lucide-react';

import { cn } from '@/lib/utils';

import type { ResumeListItem } from './resumeList';

const ICONS: Record<Exclude<ResumeListItem['status'], 'reading'>, { icon: LucideIcon; className: string }> = {
  uploading: { icon: UploadIcon, className: 'bg-muted text-foreground' },
  refused: { icon: XIcon, className: 'bg-danger text-danger-foreground' },
  incomplete: { icon: PencilLineIcon, className: 'bg-warning text-warning-foreground' },
  not_added: { icon: XIcon, className: 'bg-danger text-danger-foreground' },
  ready: { icon: CheckIcon, className: 'bg-success text-success-foreground' },
  saved: { icon: UserCheckIcon, className: 'bg-sun-soft text-sun-foreground' },
};

/**
 * The picture in front of a resume: a page that is scanned while the AI reads it, then an icon that pops in.
 * Decoration only: the badge beside it says the status.
 */
export function ResumeStatusIcon({ status, isMoving }: { status: ResumeListItem['status']; isMoving: boolean }) {
  if (status === 'reading') {
    return (
      <span
        aria-hidden
        className="relative flex h-13 w-11 shrink-0 flex-col justify-center gap-1.5 overflow-hidden rounded-md border-2 border-primary bg-background px-2"
      >
        <span className="h-1 w-full rounded-full bg-border" />
        <span className="h-1 w-3/4 rounded-full bg-border" />
        <span className="h-1 w-full rounded-full bg-border" />
        <span className="h-1 w-1/2 rounded-full bg-border" />
        <span
          className={cn(
            'absolute inset-x-0 top-0 h-3 border-b-3 border-coral bg-coral-soft/60 [--scan-distance:2.25rem]',
            isMoving && 'motion-safe:animate-scan',
          )}
        />
      </span>
    );
  }
  const { icon: Icon, className } = ICONS[status];
  return (
    <span
      // A new status is a new element, so its icon pops in again.
      key={status}
      aria-hidden
      className={cn(
        'flex size-11 shrink-0 items-center justify-center rounded-full motion-safe:animate-in motion-safe:duration-300 motion-safe:zoom-in-50 motion-safe:fade-in',
        className,
      )}
    >
      <Icon className={cn('size-5', status === 'uploading' && isMoving && 'motion-safe:animate-twinkle')} />
    </span>
  );
}
