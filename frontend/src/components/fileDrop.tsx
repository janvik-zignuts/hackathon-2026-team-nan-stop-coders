'use client';

import { UploadIcon } from 'lucide-react';
import { useRef, useState, type ReactNode } from 'react';

import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

import { FileDropArt } from './fileDropArt';

type FileDropProps = {
  title: string;
  /** What happened or what to do. Announced when it changes. */
  description: ReactNode;
  /** Same format as the native attribute, such as ".pdf,.docx". A dropped file is not filtered by it. */
  accept: string;
  buttonLabel: string;
  isBusy?: boolean;
  /** Highlights the area and animates the picture while a file is being read. */
  isReading?: boolean;
  /** Four short labels of what the reading looks for. They light up in turn while `isReading`. */
  lookingFor?: readonly [string, string, string, string];
  /** More buttons, such as "Remove file". */
  actions?: ReactNode;
  className?: string;
} & (
  | { onFile: (file: File) => void; onFiles?: undefined }
  /** Lets people pick or drop several files at once. */
  | { onFiles: (files: File[]) => void; onFile?: undefined }
);

/** Pick a file with the button or drop it on the area. The caller checks type and size. */
export function FileDrop({
  title,
  description,
  accept,
  buttonLabel,
  onFile,
  onFiles,
  isBusy = false,
  isReading = false,
  lookingFor,
  actions,
  className,
}: FileDropProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [isOver, setIsOver] = useState(false);

  const take = (files: File[]) => {
    if (!files.length) return;
    if (onFiles) onFiles(files);
    else onFile(files[0]);
  };

  return (
    <div
      className={cn(
        'flex flex-wrap items-center gap-5 rounded-xl border-2 border-dashed border-input px-6 py-5 transition-colors',
        isReading && 'border-solid border-primary bg-secondary',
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
        if (!isBusy) take([...event.dataTransfer.files]);
      }}
    >
      <FileDropArt isReading={isReading} />
      <div className="flex min-w-0 flex-[1_1_13.75rem] flex-col gap-2">
        <strong className="break-words">{title}</strong>
        <p role="status">{description}</p>
        {isReading && lookingFor && (
          <ul aria-label="AI looks for" className="flex flex-wrap gap-2 py-1">
            {lookingFor.map((label, index) => (
              <li
                key={label}
                className="rounded-sm bg-background px-2.5 py-1 text-sm font-bold motion-safe:animate-looking-for"
                style={{ animationDelay: `${index * 1.5}s` }}
              >
                {label}
              </li>
            ))}
          </ul>
        )}
        <div className="flex flex-wrap gap-3">
          <input
            ref={inputRef}
            type="file"
            accept={accept}
            multiple={!!onFiles}
            className="hidden"
            tabIndex={-1}
            aria-hidden
            onChange={(event) => {
              // Copied, because clearing the input empties its own list.
              const files = [...(event.target.files ?? [])];
              // Cleared so that choosing the same file again still counts as a change.
              event.target.value = '';
              take(files);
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
