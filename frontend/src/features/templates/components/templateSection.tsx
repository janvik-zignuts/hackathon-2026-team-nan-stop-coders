'use client';

import { useState } from 'react';
import { toast } from 'sonner';

import { AsyncContent } from '@/components/asyncContent';
import { ConfirmDialog } from '@/components/confirmDialog';
import { Modal } from '@/components/modal';
import { PageHeader } from '@/components/pageHeader';
import { Button } from '@/components/ui/button';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useApplyStarter } from '../api/hooks/useApplyStarter';
import { useRegenerateQuestion } from '../api/hooks/useRegenerateQuestion';
import { useRemoveQuestion } from '../api/hooks/useRemoveQuestion';
import { useSaveRounds } from '../api/hooks/useSaveRounds';
import { useStarterTemplates } from '../api/hooks/useStarterTemplates';
import { useTemplate } from '../api/hooks/useTemplate';
import type { Question, Round, StarterTemplate } from '../types';
import { AddRoundForm } from './addRoundForm';
import { CandidatePreview } from './candidatePreview';
import { QuestionList } from './questionList';
import { RoundsPanel } from './roundsPanel';
import { StarterTemplates } from './starterTemplates';

const showError = (error: Error) => toast.error(error.message);

export function TemplateSection() {
  const { data, error, refetch } = useTemplate();
  const starters = useStarterTemplates();
  const saveRounds = useSaveRounds();
  const applyStarter = useApplyStarter();
  const regenerate = useRegenerateQuestion();
  const removeQuestion = useRemoveQuestion();
  const { can } = usePermissions();
  const canEdit = can('templates.update');

  // Rounds that are changed but not saved. null shows the saved ones.
  const [draft, setDraft] = useState<Round[] | null>(null);
  const [openDialog, setOpenDialog] = useState<'round' | 'preview' | null>(null);
  const [removing, setRemoving] = useState<Question | null>(null);
  const [starting, setStarting] = useState<StarterTemplate | null>(null);

  const rounds = draft ?? data?.rounds ?? [];
  const minutes = rounds.reduce((sum, round) => sum + round.minutes, 0);

  return (
    <>
      <PageHeader
        title={data ? `${data.jobTitle} template` : 'Template'}
        description={
          data &&
          `${rounds.length} ${rounds.length === 1 ? 'round' : 'rounds'}, ${minutes} minutes. Used for every candidate for this position.`
        }
        actions={
          <Button type="button" variant="outline" disabled={!data} onClick={() => setOpenDialog('preview')}>
            Preview as a candidate
          </Button>
        }
      />
      <AsyncContent data={data} error={error} onRetry={() => void refetch()} loadingLabel="Loading the template…">
        {(template) => (
          <>
            <RoundsPanel
              rounds={rounds}
              canEdit={canEdit}
              isSaving={saveRounds.isPending}
              onWeightChange={(id, weight) =>
                setDraft(rounds.map((round) => (round.id === id ? { ...round, weight } : round)))
              }
              onRemove={(id) => setDraft(rounds.filter((round) => round.id !== id))}
              onAdd={() => setOpenDialog('round')}
              onSave={() =>
                saveRounds.mutate(rounds, {
                  onSuccess: () => {
                    setDraft(null);
                    toast.success('Template saved.');
                  },
                  onError: showError,
                })
              }
            />
            <section aria-labelledby="questions-title" className="flex flex-col gap-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 id="questions-title">Questions</h2>
                <span className="text-muted-foreground">Suggested by AI from the job description</span>
              </div>
              <QuestionList
                questions={template.questions}
                actions={
                  canEdit
                    ? {
                        regeneratingId: regenerate.isPending ? regenerate.variables : undefined,
                        onRegenerate: ({ id }) =>
                          regenerate.mutate(id, {
                            onSuccess: ({ text }) => toast.success(`New question: ${text}`),
                            onError: showError,
                          }),
                        onRemove: setRemoving,
                      }
                    : undefined
                }
              />
            </section>
          </>
        )}
      </AsyncContent>

      {canEdit && (
        <AsyncContent
          data={starters.data}
          error={starters.error}
          onRetry={() => void starters.refetch()}
          loadingLabel="Loading ready-made templates…"
        >
          {(items) => <StarterTemplates starters={items} onUse={setStarting} />}
        </AsyncContent>
      )}

      <Modal
        open={openDialog === 'round'}
        onOpenChange={(open) => !open && setOpenDialog(null)}
        title="Add a round"
        description="It starts at 0%. Give it a weight, then save the template."
      >
        <AddRoundForm
          onAdd={(input) => {
            setDraft([
              ...rounds,
              {
                ...input,
                id: crypto.randomUUID(),
                minutes: Number(input.minutes),
                weight: 0,
                isCustom: true,
                hasCodingTest: false,
              },
            ]);
            setOpenDialog(null);
          }}
        />
      </Modal>
      <Modal
        open={openDialog === 'preview'}
        onOpenChange={(open) => !open && setOpenDialog(null)}
        title="What the candidate sees"
        description={`${minutes} minutes in total. Weights and questions stay hidden.`}
      >
        <CandidatePreview rounds={rounds} />
      </Modal>
      <ConfirmDialog
        open={!!removing}
        onOpenChange={(open) => !open && setRemoving(null)}
        title="Remove this question?"
        description={removing?.text}
        confirmLabel="Remove"
        isConfirming={removeQuestion.isPending}
        onConfirm={() => {
          if (!removing) return;
          removeQuestion.mutate(removing.id, {
            onSuccess: () => {
              toast.success('Question removed.');
              setRemoving(null);
            },
            onError: showError,
          });
        }}
      />
      <ConfirmDialog
        open={!!starting}
        onOpenChange={(open) => !open && setStarting(null)}
        title={`Use the ${starting?.name ?? ''} template?`}
        description="It replaces the rounds, weights and questions you have now."
        confirmLabel="Replace"
        isConfirming={applyStarter.isPending}
        onConfirm={() => {
          if (!starting) return;
          applyStarter.mutate(starting.id, {
            onSuccess: () => {
              setDraft(null);
              toast.success(`Now using the ${starting.name} template.`);
              setStarting(null);
            },
            onError: showError,
          });
        }}
      />
    </>
  );
}
