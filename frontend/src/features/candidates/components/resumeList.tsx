import { Trash2Icon } from 'lucide-react';
import Link from 'next/link';
import type { ComponentProps } from 'react';

import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';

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
  reading: { label: 'AI is reading', variant: 'secondary' },
  incomplete: { label: 'Needs details', variant: 'warning' },
  not_added: { label: 'Not added', variant: 'destructive' },
  ready: { label: 'Ready', variant: 'success' },
  saved: { label: 'Saved', variant: 'sun' },
};

type ResumeListProps = {
  items: ResumeListItem[];
  openKey: number | null;
  isLocked: boolean;
  onOpen: (key: number) => void;
  onRemove: (key: number) => void;
};

/** The uploaded resumes, each with its status. */
export function ResumeList({ items, openKey, isLocked, onOpen, onRemove }: ResumeListProps) {
  return (
    <ul className="flex flex-col gap-3">
      {items.map(({ key, title, filename, status, note, applicationId }) => (
        <li
          key={key}
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border bg-card px-5 py-3.5"
        >
          <div className="flex min-w-0 flex-[1_1_16rem] flex-col gap-1">
            <p className="flex flex-wrap items-center gap-2">
              <strong className="wrap-anywhere">{title}</strong>
              <Badge variant={STATUS[status].variant}>{STATUS[status].label}</Badge>
            </p>
            {title !== filename && <p className="text-sm wrap-anywhere text-muted-foreground">{filename}</p>}
            {note && <p className="text-sm">{note}</p>}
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
        </li>
      ))}
    </ul>
  );
}
