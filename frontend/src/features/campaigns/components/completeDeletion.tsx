'use client';

import { useState } from 'react';

import { ConfirmDialog } from '@/components/confirmDialog';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { useCompleteDeletion } from '../api/hooks/useCompleteDeletion';
import { errorText } from '../display';

type CompleteDeletionProps = { requestId: string; name: string; canComplete: boolean };

/** Deletes a person's data for good. Only the organisation's owner can. */
export function CompleteDeletion({ requestId, name, canComplete }: CompleteDeletionProps) {
  const complete = useCompleteDeletion();
  const [isAsking, setIsAsking] = useState(false);
  if (!canComplete) return <p>Only the owner of your organisation can delete the data.</p>;

  return (
    <>
      <Button
        type="button"
        variant="outline-destructive"
        size="sm"
        className="self-start"
        disabled={complete.isPending}
        onClick={() => setIsAsking(true)}
      >
        Delete their data
        <span className="sr-only"> of {name}</span>
      </Button>
      <ConfirmDialog
        open={isAsking}
        onOpenChange={setIsAsking}
        title={`Delete the data of ${name}?`}
        description="Their details, resume, answers, marks, ratings, notes and messages are removed for good. The stage and the decisions stay. They get one last email."
        confirmLabel="Delete for good"
        isConfirming={complete.isPending}
        onConfirm={() =>
          complete.mutate(requestId, {
            onSuccess: ({ resume_deleted: isResumeDeleted }) =>
              isResumeDeleted === false
                ? notify.warning(
                    'The data is deleted, but the resume file is not. Try it again under "Deletion requests".',
                  )
                : notify.success('The data is deleted.'),
            onError: (error) => notify.danger(errorText(error)),
            onSettled: () => setIsAsking(false),
          })
        }
      />
    </>
  );
}
