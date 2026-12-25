'use client';

import { UploadIcon } from 'lucide-react';
import { useRef, useState, type ReactNode } from 'react';

import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

import { Illustration } from './illustration';

type FileDropProps = {
  title: string;
  /** What happened or what to do. Announced when it changes. */
  description: ReactNode;
  /** Same format as the native attribute, such as ".pdf,.docx". A dropped file is not filtered by it. */
  accept: string;
  buttonLabel: string;
  /** With `isMultiple`, called once for each file. */
  onFile: (file: File) => void;
  isMultiple?: boolean;
  isBusy?: boolean;
  /** More buttons, such as "Remove file". */
  actions?: ReactNode;
  className?: string;
};

/** Pick a file with the button or drop it on the area. The caller checks type and size. */
export function FileDrop({
  title,
  description,
  accept,
  buttonLabel,
  onFile,
  isMultiple = false,
  isBusy = false,
  actions,
  className,
}: FileDropProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [isOver, setIsOver] = useState(false);

  return (
    <div
      className={cn(
        'flex flex-wrap items-center gap-5 rounded-xl border-2 border-dashed border-input px-6 py-5 transition-colors',
        isOver && 'bg-muted',
        className,
      )}
      onDragOver={(event) => {
        event.preventDefault();
        setIsOver(true);
      }}
      onDragLeave={() => setIsOver(false)}
      onDrop={(event) => {
        event.preventDefault();
        setIsOver(false);
        const files = [...event.dataTransfer.files].slice(0, isMultiple ? undefined : 1);
        if (!isBusy) files.forEach((file) => onFile(file));
      }}
    >
      <Illustration name="file-drop" size={116} />
      <div className="flex min-w-0 flex-[1_1_13.75rem] flex-col gap-2">
        <strong className="break-words">{title}</strong>
        <p role="status">{description}</p>
        <div className="flex flex-wrap gap-3">
          <input
            ref={inputRef}
            type="file"
            accept={accept}
            multiple={isMultiple}
            className="hidden"
            tabIndex={-1}
            aria-hidden
            onChange={(event) => {
              const files = [...(event.target.files ?? [])];
              // Cleared so that choosing the same file again still counts as a change.
              event.target.value = '';
              files.forEach((file) => onFile(file));
            }}
          />
          <Button type="button" variant="outline" disabled={isBusy} onClick={() => inputRef.current?.click()}>
            <UploadIcon aria-hidden />
            {buttonLabel}
          </Button>
          {actions}
        </div>
      </div>
    </div>
  );
}
