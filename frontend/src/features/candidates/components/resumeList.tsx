import { Trash2Icon } from 'lucide-react';
import Link from 'next/link';
import type { ComponentProps } from 'react';

import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

import { ResumeStatusIcon } from './resumeStatusIcon';

export type ResumeListItem = {
  key: number;
  title: string;
  filename: string;
  status: 'uploading' | 'refused' | 'reading' | 'incomplete' | 'not_added' | 'ready' | 'saved';
  /** What to do, or why it was not added. */
  note: string;
  applicationId: string;
};

const STATUS: Record<ResumeListItem['status'], { label: string; variant: ComponentProps<typeof Badge>['variant'] }> = {
  uploading: { label: 'Uploading', variant: 'secondary' },
  refused: { label: 'Not uploaded', variant: 'destructive' },
  reading: { label: 'AI is reading', variant: 'plain' },
  incomplete: { label: 'Needs details', variant: 'warning' },
  not_added: { label: 'Not added', variant: 'destructive' },
  ready: { label: 'Ready', variant: 'success' },
  saved: { label: 'Saved', variant: 'sun' },
};

type ResumeListProps = {
  items: ResumeListItem[];
  openKey: number | null;
  isLocked: boolean;
  /** The status could not be loaded, so nothing should look as if it still moves. */
  isStalled: boolean;
  onOpen: (key: number) => void;
  onRemove: (key: number) => void;
};

/** The uploaded resumes, each with its status. */
export function ResumeList({ items, openKey, isLocked, isStalled, onOpen, onRemove }: ResumeListProps) {
  return (
    <ul className="flex flex-col gap-3">
      {items.map(({ key, title, filename, status, note, applicationId }) => {
        const isReading = status === 'reading';
        const isMoving = status === 'uploading' || (isReading && !isStalled);
        return (
          <li
            key={key}
            className={cn(
              'relative flex flex-wrap items-center justify-between gap-3 overflow-hidden rounded-xl border bg-card px-5 py-3.5 transition-colors duration-300 motion-reduce:transition-none',
              isReading && 'border-primary bg-secondary',
            )}
          >
            <div className="flex min-w-0 flex-[1_1_16rem] items-center gap-4">
              <ResumeStatusIcon status={status} isMoving={isMoving} />
              <div className="flex min-w-0 flex-col gap-1">
                <p className="flex flex-wrap items-center gap-2">
                  <strong className="wrap-anywhere">{title}</strong>
                  <Badge variant={STATUS[status].variant}>{STATUS[status].label}</Badge>
                </p>
                {title !== filename && <p className="text-sm wrap-anywhere text-muted-foreground">{filename}</p>}
                {isReading && <p className="text-sm">Finding contact details, experience and skills…</p>}
                {note && <p className="text-sm">{note}</p>}
              </div>
            </div>
            {status === 'saved' ? (
              <Button
                variant="outline"
                size="sm"
                nativeButton={false}
                render={<Link href={`/candidates/${applicationId}`} />}
              >
                Open profile<span className="sr-only"> of {title}</span>
              </Button>
            ) : (
              <div className="flex flex-wrap gap-2">
                {status !== 'uploading' && status !== 'refused' && (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    aria-pressed={key === openKey}
                    disabled={isLocked}
                    onClick={() => onOpen(key)}
                  >
                    {key === openKey ? 'Open below' : 'Check details'}
                    <span className="sr-only"> of {title}</span>
                  </Button>
                )}
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  aria-label={`Remove ${filename}`}
                  disabled={isLocked}
                  onClick={() => onRemove(key)}
                >
                  <Trash2Icon aria-hidden />
                </Button>
              </div>
            )}
            {isMoving && (
              <div
                aria-hidden
                className="absolute inset-x-0 bottom-0 h-1 overflow-hidden bg-border motion-reduce:hidden"
              >
                <div className="h-full w-2/5 animate-progress bg-primary" />
              </div>
            )}
          </li>
        );
      })}
    </ul>
  );
}
