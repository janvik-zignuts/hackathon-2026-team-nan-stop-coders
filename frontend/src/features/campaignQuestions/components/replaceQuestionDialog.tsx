'use client';

import { ConfirmDialog } from '@/components/confirmDialog';
import { notify } from '@/lib/notify';

import { useAnotherQuestion } from '../api/hooks/useAnotherQuestion';

type ReplaceQuestionDialogProps = {
  campaignId: string;
  stepId: string | undefined;
  /** The question to replace. Null keeps it closed. */
  question: { id: string; body: string } | null;
  onClose: () => void;
};

/** Asks first, because the old question, also one that a person wrote or edited, is gone afterwards. */
export function ReplaceQuestionDialog({ campaignId, stepId, question, onClose }: ReplaceQuestionDialogProps) {
  const another = useAnotherQuestion(campaignId);
  return (
    <ConfirmDialog
      open={!!question}
      onOpenChange={(open) => !open && onClose()}
      title="Get another question from AI?"
      description="The new one checks the same skill and replaces this question, with any changes you made to it. You cannot undo this. Read the new one before you approve it."
      confirmLabel={another.isPending ? 'Writing…' : 'Replace question'}
      cancelLabel="Keep it"
      confirmVariant="default"
      isConfirming={another.isPending}
      onConfirm={() =>
        question &&
        stepId &&
        another.mutate(
          { stepId, questionId: question.id },
          {
            onSuccess: (result) => {
              if (result === 'done') notify.success('AI wrote another question. Please read it.');
              else notify.info('This takes longer than usual. The new question shows here when it is ready.');
              onClose();
            },
            onError: (error) => {
              notify.danger(error.message);
              onClose();
            },
          },
        )
      }
    />
  );
}
