'use client';

import { useId } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { Textarea } from '@/components/ui/textarea';

import { useMessagePreview } from '../api/hooks/useMessagePreview';
import { MAX_MESSAGE } from '../schema';
import type { PreviewBody } from '../types';

type MessageEditorProps = {
  applicationId: string;
  /** null while the interview time is not complete, because the email names it. */
  preview: PreviewBody | null;
  /** null: the standard text. */
  message: string | null;
  /** Leave it out when the API sends only the standard text. */
  onMessageChange?: (message: string | null) => void;
};

/** The email that the candidate gets, to read and to change before it is sent. */
export function MessageEditor({ applicationId, preview, message, onMessageChange }: MessageEditorProps) {
  const id = useId();
  const { data, error, refetch } = useMessagePreview(applicationId, preview);

  return (
    <section aria-labelledby={`${id}-title`} className="flex flex-col gap-3 rounded-xl bg-muted p-4">
      <h3 id={`${id}-title`}>The email they get</h3>
      {preview ? (
        <AsyncContent
          data={data}
          error={error}
          onRetry={() => void refetch()}
          loadingLabel="Loading the email…"
          skeleton={<Skeleton className="h-40 rounded-lg motion-reduce:animate-none" />}
        >
          {({ subject, body }) => (
            <>
              <p className="font-bold wrap-anywhere">{subject}</p>
              {onMessageChange ? (
                <>
                  <label htmlFor={id} className="sr-only">
                    Text of the email
                  </label>
                  <Textarea
                    id={id}
                    value={message ?? body}
                    maxLength={MAX_MESSAGE}
                    className="max-h-72 bg-background"
                    aria-describedby={`${id}-help`}
                    onChange={(event) => onMessageChange(event.target.value)}
                  />
                  <p id={`${id}-help`} className="text-muted-foreground">
                    You can change the text. Keep [personal link] where it is: it becomes their own link.
                    {message !== null && ' If you changed the time after the text, check the time in it too.'}
                  </p>
                  {message !== null && (
                    <Button
                      type="button"
                      variant="outline"
                      className="self-start"
                      onClick={() => onMessageChange(null)}
                    >
                      Use the standard text again
                    </Button>
                  )}
                </>
              ) : (
                <p className="wrap-anywhere whitespace-pre-line">{body}</p>
              )}
            </>
          )}
        </AsyncContent>
      ) : (
        <p>Choose the time first. Then the email shows here.</p>
      )}
    </section>
  );
}
