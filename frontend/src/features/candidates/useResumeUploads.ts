'use client';

import { useEffect, useRef, useState } from 'react';

import { useUploadResume } from './api/hooks/useUploadResume';
import { isResumeFile, RESUME_FILE_ERROR } from './resumeFile';

/** The API reads, and adds, this many at once. */
export const MAX_RESUMES = 50;
const PARALLEL_UPLOADS = 3;

export type ResumeUpload = {
  key: number;
  filename: string;
  /** Empty until the file is uploaded. */
  readingId: string;
  /** Why the file could not be uploaded. */
  error: string;
};

/** Several resume files, uploaded a few at a time. */
export function useResumeUploads() {
  const { mutateAsync } = useUploadResume();
  const [uploads, setUploads] = useState<ResumeUpload[]>([]);
  const queue = useRef<{ key: number; file: File }[]>([]);
  const running = useRef(0);
  const nextKey = useRef(0);

  // Leaving the page drops the files that are still waiting for their turn.
  useEffect(() => () => void (queue.current = []), []);

  const patch = (key: number, change: Partial<ResumeUpload>) =>
    setUploads((current) => current.map((upload) => (upload.key === key ? { ...upload, ...change } : upload)));

  const work = async () => {
    running.current += 1;
    for (let next = queue.current.shift(); next; next = queue.current.shift()) {
      const { key, file } = next;
      try {
        patch(key, { readingId: await mutateAsync(file) });
      } catch (error) {
        patch(key, { error: error instanceof Error ? error.message : 'The file could not be uploaded.' });
      }
    }
    running.current -= 1;
  };

  /** Gives back how many files did not fit. */
  const add = (files: readonly File[]): number => {
    const accepted = files.slice(0, Math.max(MAX_RESUMES - uploads.length, 0));
    const added = accepted.map((file) => {
      const key = nextKey.current;
      nextKey.current += 1;
      const error = isResumeFile(file) ? '' : RESUME_FILE_ERROR;
      if (!error) queue.current.push({ key, file });
      return { key, filename: file.name, readingId: '', error };
    });
    setUploads((current) => [...current, ...added]);
    for (let count = running.current; count < PARALLEL_UPLOADS; count += 1) void work();
    return files.length - accepted.length;
  };

  const remove = (key: number) => {
    queue.current = queue.current.filter((item) => item.key !== key);
    setUploads((current) => current.filter((upload) => upload.key !== key));
  };

  return { uploads, add, remove };
}
