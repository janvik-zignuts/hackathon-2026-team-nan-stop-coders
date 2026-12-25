'use client';

import { Trash2Icon } from 'lucide-react';
import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { Modal, ModalCancel, ModalFooter } from '@/components/modal';
import { OptionCard } from '@/components/optionCard';
import { PageControls } from '@/components/pageControls';
import { SearchInput } from '@/components/searchInput';
import { SelectField } from '@/components/selectField';
import { Button } from '@/components/ui/button';
import { useLocalPagination } from '@/lib/hooks/useLocalPagination';
import { notify } from '@/lib/notify';
import { plural } from '@/lib/plural';

import { useAddFromSaved } from '../../api/hooks/useAddFromSaved';
import { useDeleteSavedQuestion } from '../../api/hooks/useDeleteSavedQuestion';
import { useSavedQuestions } from '../../api/hooks/useSavedQuestions';
import { errorText, questionTypeLabels } from '../../display';
import type { SavedQuestion, Skill } from '../../types';

type ChooserProps = { campaignId: string; jobId: string; skills: Skill[]; onClose: () => void };

/** Questions that the organisation kept from other campaigns. */
export function SavedQuestionsDialog({ open, ...props }: ChooserProps & { open: boolean }) {
  return (
    <Modal
      open={open}
      onOpenChange={(next) => !next && props.onClose()}
      title="Saved questions"
      description="They are copied into this test and approved right away."
      size="lg"
    >
      {open && <Chooser {...props} />}
    </Modal>
  );
}

function Chooser({ campaignId, jobId, skills, onClose }: ChooserProps) {
  const [search, setSearch] = useState('');
  const { page, pageSize, setPage, setPageSize } = useLocalPagination();
  /** The questions themselves, so that they stay chosen on another page. */
  const [chosen, setChosen] = useState<ReadonlyMap<string, SavedQuestion>>(new Map());
  const [skillId, setSkillId] = useState<string | null>(null);
  /** The question whose delete button was pressed once. */
  const [removing, setRemoving] = useState<string | null>(null);
  const saved = useSavedQuestions({ search: search.trim(), page, page_size: pageSize });
  const add = useAddFromSaved(campaignId, jobId);
  const remove = useDeleteSavedQuestion();
  const onError = (error: unknown) => notify.danger(errorText(error));

  const names = new Set(skills.map((skill) => skill.name.trim().toLowerCase()));
  const needsSkill = [...chosen.values()].some((question) => !names.has(question.skill.trim().toLowerCase()));

  const toggle = (question: SavedQuestion) => {
    const next = new Map(chosen);
    if (!next.delete(question.id)) next.set(question.id, question);
    setChosen(next);
  };

  return (
    <div className="flex flex-col gap-4">
      <SearchInput
        label="Search by question or skill"
        placeholder="Search saved questions"
        value={search}
        onValueChange={(next) => {
          setSearch(next);
          setPage(1);
        }}
        containerClassName="max-w-none"
      />
      <AsyncContent
        data={saved.data}
        error={saved.error}
        onRetry={() => void saved.refetch()}
        loadingLabel="Loading saved questions…"
      >
        {({ items, total }) => (
          <>
            {items.length ? (
              <ul
                aria-busy={saved.isPlaceholderData}
                className="flex flex-col gap-3 transition-opacity aria-busy:opacity-60"
              >
                {items.map((question) => (
                  <li key={question.id} className="flex items-start gap-2">
                    <OptionCard
                      className="min-w-0 flex-1"
                      checked={chosen.has(question.id)}
                      description={`${questionTypeLabels[question.type]}, ${question.skill}, ${plural(question.marks, 'mark')}`}
                      onChange={() => toggle(question)}
                    >
                      <span className="line-clamp-4 wrap-break-word">{question.body}</span>
                    </OptionCard>
                    {removing === question.id ? (
                      <Button
                        type="button"
                        variant="destructive"
                        size="sm"
                        disabled={remove.isPending}
                        onClick={() =>
                          remove.mutate(question.id, {
                            onSuccess: () => {
                              const next = new Map(chosen);
                              next.delete(question.id);
                              setChosen(next);
                              if (items.length === 1 && page > 1) setPage(page - 1);
                            },
                            onError,
                            onSettled: () => setRemoving(null),
                          })
                        }
                      >
                        Delete for everyone
                      </Button>
                    ) : (
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        aria-label="Delete this saved question"
                        onClick={() => setRemoving(question.id)}
                      >
                        <Trash2Icon aria-hidden />
                      </Button>
                    )}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-muted-foreground">
                {search
                  ? 'No saved question matches.'
                  : 'No saved questions yet. Press "Save for later" on a question.'}
              </p>
            )}
            <PageControls
              page={page}
              pageSize={pageSize}
              total={total}
              onPageChange={setPage}
              onPageSizeChange={setPageSize}
            />
          </>
        )}
      </AsyncContent>
      {needsSkill && (
        <SelectField
          label="Skill for questions that do not fit a skill of this job"
          value={skillId}
          onValueChange={setSkillId}
          options={skills.map((skill) => ({ value: skill.id, label: skill.name }))}
          required
        />
      )}
      <ModalFooter isBusy={add.isPending}>
        <ModalCancel />
        <Button
          type="button"
          disabled={!chosen.size || (needsSkill && !skillId) || add.isPending}
          onClick={() =>
            add.mutate(
              { ids: [...chosen.keys()], skillId: needsSkill && skillId ? skillId : undefined },
              {
                onSuccess: () => {
                  notify.success(`${plural(chosen.size, 'question')} added.`);
                  onClose();
                },
                onError,
              },
            )
          }
        >
          {add.isPending ? 'Adding…' : `Add ${chosen.size ? plural(chosen.size, 'question') : 'questions'}`}
        </Button>
      </ModalFooter>
    </div>
  );
}
