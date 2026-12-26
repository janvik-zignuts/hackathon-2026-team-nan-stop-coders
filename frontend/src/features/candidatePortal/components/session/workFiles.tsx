'use client';

import { FileIcon } from 'lucide-react';
import { useState } from 'react';

import { FileDrop } from '@/components/fileDrop';
import { Button } from '@/components/ui/button';

import { useAddWorkFile } from '../../api/hooks/useAddWorkFile';
import { useRemoveWorkFile } from '../../api/hooks/useRemoveWorkFile';
import { errorText } from '../../display';
import { fileSize } from '../../fileSize';
import { MAX_WORK_FILE_BYTES } from '../../schema';
import type { WorkFile } from '../../types';

type WorkFilesProps = {
  attemptId: string;
  files: WorkFile[];
  /** Such as `.pdf`. */
  extensions: string[];
  maxFiles: number;
  isLocked: boolean;
};

/** The candidate's own files. Each one is saved as soon as it is added. */
export function WorkFiles({ attemptId, files, extensions, maxFiles, isLocked }: WorkFilesProps) {
  const add = useAddWorkFile(attemptId);
  const remove = useRemoveWorkFile(attemptId);
  const [problem, setProblem] = useState<string | null>(null);
  const isFull = files.length >= maxFiles;
  const isBusy = add.isPending || remove.isPending;

  const send = (file: File) => {
    add.reset();
    remove.reset();
    const isAccepted = extensions.some((extension) => file.name.toLowerCase().endsWith(extension));
    if (!isAccepted)
      return setProblem(`This file cannot be used here. Please add one of these: ${extensions.join(', ')}.`);
    if (file.size > MAX_WORK_FILE_BYTES) return setProblem('The file is too large. The limit is 10 MB.');
    setProblem(null);
    add.mutate(file);
  };

  const error = problem ?? (add.error ? errorText(add.error) : remove.error ? errorText(remove.error) : null);

  return (
    <div className="flex flex-col gap-4">
      <FileDrop
        title={isFull ? `You have added ${maxFiles} files` : 'Add your files'}
        description={
          add.isPending
            ? 'Uploading…'
            : isFull
              ? 'Remove one first to add another.'
              : `${extensions.join(', ')}, up to 10 MB each and ${maxFiles} files at most.`
        }
        accept={extensions.join(',')}
        buttonLabel="Choose a file"
        isBusy={isBusy || isFull || isLocked}
        onFile={send}
      />
      {error && (
        <p role="alert" className="rounded-lg bg-danger p-4 text-danger-foreground">
          {error}
        </p>
      )}
      {files.length > 0 && (
        <ul aria-label="Your files" className="flex flex-col gap-2">
          {files.map(({ id, filename, size }) => (
            <li key={id} className="flex flex-wrap items-center gap-3 rounded-lg border p-3">
              <FileIcon aria-hidden className="size-5 shrink-0 text-primary" />
              <span className="min-w-0 flex-1 font-bold wrap-anywhere">{filename}</span>
              <span className="text-muted-foreground tabular-nums">{fileSize(size)}</span>
              <Button type="button" variant="ghost" disabled={isBusy || isLocked} onClick={() => remove.mutate(id)}>
                Remove<span className="sr-only"> {filename}</span>
              </Button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
