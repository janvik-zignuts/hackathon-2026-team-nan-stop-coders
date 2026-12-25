'use client';

import { SendIcon, Trash2Icon } from 'lucide-react';
import { useEffect, useId } from 'react';
import { useFormState } from 'react-hook-form';

import { KeyValueList } from '@/components/keyValueList';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { formatDay } from '@/lib/formatDate';

import { LANGUAGE_LABELS, ROLE_DISPLAY, VOICE_LABELS } from '../labels';
import { toInterviewerInput } from '../schema';
import type { Interviewer } from '../types';

type PublishPanelProps = {
  interviewer: Interviewer;
  onPublish: () => void;
  onDelete: () => void;
  onDirtyChange: (isDirty: boolean) => void;
};

/** The values in use, with publishing and deleting. Use inside the interviewer's FormProvider. */
export function PublishPanel({ interviewer, onPublish, onDelete, onDirtyChange }: PublishPanelProps) {
  const { published, has_changes, version, published_at } = interviewer;
  const { isDirty, isSubmitting } = useFormState();
  const reasonId = useId();

  // The page asks before it throws unsaved typing away.
  useEffect(() => {
    onDirtyChange(isDirty);
    return () => onDirtyChange(false);
  }, [isDirty, onDirtyChange]);

  const reason = isDirty
    ? 'Save your changes before you publish.'
    : has_changes
      ? 'The saved draft is not in use until you publish it.'
      : 'There are no changes to publish.';
  const values = published && toInterviewerInput(published);

  return (
    <div className="flex min-w-0 flex-col gap-4">
      <Panel tone="mint">
        <h2>In use now</h2>
        {values ? (
          <>
            <KeyValueList
              items={[
                { label: 'Name', value: values.name },
                { label: 'Role', value: ROLE_DISPLAY[values.role].label },
                { label: 'Voice', value: VOICE_LABELS[values.voice] },
                { label: 'Language', value: LANGUAGE_LABELS[values.language] },
                { label: 'Version', value: version },
                ...(published_at ? [{ label: 'Published', value: formatDay(published_at) }] : []),
              ]}
            />
            <details>
              <summary className="min-h-11 cursor-pointer content-center font-bold">Published instructions</summary>
              <p className="wrap-anywhere whitespace-pre-wrap">{values.instructions}</p>
            </details>
          </>
        ) : (
          <p>Never published. Publish the draft to put it in use.</p>
        )}
        <Button
          type="button"
          disabled={!has_changes || isDirty || isSubmitting}
          aria-describedby={reasonId}
          onClick={onPublish}
        >
          <SendIcon aria-hidden />
          Publish
        </Button>
        <p id={reasonId} className="text-sm">
          {reason}
        </p>
      </Panel>

      <Panel>
        <h2>Delete this interviewer</h2>
        <p>Nobody can choose it any more.</p>
        <Button type="button" variant="outline-destructive" className="self-start" onClick={onDelete}>
          <Trash2Icon aria-hidden />
          Delete interviewer
        </Button>
      </Panel>
    </div>
  );
}
