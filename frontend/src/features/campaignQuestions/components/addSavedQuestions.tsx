'use client';

import { CircleAlertIcon, LoaderCircleIcon, LibraryIcon, SearchXIcon } from 'lucide-react';
import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { LinearProgress } from '@/components/linearProgress';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { OptionCard } from '@/components/optionCard';
import { PageControls } from '@/components/pageControls';
import { SelectField } from '@/components/selectField';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { ApiError } from '@/lib/api/errors';
import { DEFAULT_ROWS } from '@/lib/pagination';

import { useAddFromSaved } from '../api/hooks/useAddFromSaved';
import { useSavedQuestions } from '../api/hooks/useSavedQuestions';
import { countOf, TYPE_DISPLAY } from '../labels';
import type { JobSkill, SavedQuestion } from '../types';
import { SavedQuestionFilters, type SavedQuestionFilterValues } from './savedQuestionFilters';

const NO_FILTERS: SavedQuestionFilterValues = { search: '', type: null };

type AddSavedQuestionsProps = {
  campaignId: string;
  jobId: string;
  /** The test that the questions go to. */
  stepId: string;
  skills: readonly JobSkill[];
  /** How many still fit in the test. */
  maxPicked: number;
  onAdded: (count: number) => void;
};

/**
 * The content of the pop-up that adds saved questions. Its search and page are not in the URL: they end with the
 * pop-up, and the page behind it has its own.
 */
export function AddSavedQuestions({ campaignId, jobId, stepId, skills, maxPicked, onAdded }: AddSavedQuestionsProps) {
  const [filters, setFilters] = useState(NO_FILTERS);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState<number>(DEFAULT_ROWS);
  /** In the order they were picked, also from other pages and searches. They are added in this order. */
  const [picked, setPicked] = useState<readonly SavedQuestion[]>([]);
  const [skillId, setSkillId] = useState<string | null>(null);

  const saved = useSavedQuestions({
    page,
    page_size: pageSize,
    search: filters.search.trim(),
    type: filters.type,
  });
  const add = useAddFromSaved(campaignId, jobId);

  const changeFilters = (patch: Partial<SavedQuestionFilterValues>) => {
    setFilters((current) => ({ ...current, ...patch }));
    setPage(1);
  };

  const toggle = (question: SavedQuestion) =>
    setPicked((current) =>
      current.some(({ id }) => id === question.id)
        ? current.filter(({ id }) => id !== question.id)
        : [...current, question],
    );

  // A copy goes to the skill of the same name. For the others the person chooses one.
  const ownSkills = new Set(skills.map(({ name }) => name.toLowerCase()));
  const missingSkills = [
    ...new Set(picked.filter(({ skill }) => !ownSkills.has(skill.toLowerCase())).map(({ skill }) => skill)),
  ];
  const skillError = add.error instanceof ApiError ? add.error.fieldErrors.skill_id : undefined;
  const needsSkill = missingSkills.length > 0 || !!skillError;
  const isFiltered = !!filters.search || !!filters.type;
  const isFull = picked.length >= maxPicked;

  return (
    <div className="flex flex-col gap-4">
      <SavedQuestionFilters {...filters} onChange={changeFilters} />

      <AsyncContent
        data={saved.data}
        error={saved.error}
        onRetry={() => void saved.refetch()}
        loadingLabel="Loading saved questions…"
        skeleton={
          <div className="flex flex-col gap-2">
            {Array.from({ length: 4 }, (_, index) => (
              <Skeleton key={index} className="h-18 rounded-lg" />
            ))}
          </div>
        }
      >
        {({ items }) =>
          items.length ? (
            <div className="relative overflow-hidden">
              {saved.isPlaceholderData && <LinearProgress label="Updating saved questions…" />}
              <ul
                aria-label="Saved questions"
                aria-busy={saved.isPlaceholderData}
                className="flex flex-col gap-2 transition-opacity aria-busy:opacity-60"
              >
                {items.map((question) => {
                  const isPicked = picked.some(({ id }) => id === question.id);
                  return (
                    <li key={question.id}>
                      <OptionCard
                        checked={isPicked}
                        disabled={add.isPending || (isFull && !isPicked)}
                        onChange={() => toggle(question)}
                        description={`${TYPE_DISPLAY[question.type].label} · ${question.skill} · ${countOf(question.marks, 'mark')}`}
                      >
                        <span className="line-clamp-3 wrap-anywhere">{question.body}</span>
                      </OptionCard>
                    </li>
                  );
                })}
              </ul>
            </div>
          ) : isFiltered ? (
            <EmptyState
              icon={<SearchXIcon />}
              title="No matches"
              description="Try another word or kind of question."
              actions={
                <Button type="button" variant="outline" onClick={() => changeFilters(NO_FILTERS)}>
                  Clear filters
                </Button>
              }
            />
          ) : (
            <EmptyState
              icon={<LibraryIcon />}
              title="No saved questions yet"
              description="Open the menu of a test question and choose “Save for other campaigns”. It then shows here."
            />
          )
        }
      </AsyncContent>

      <PageControls
        page={page}
        pageSize={pageSize}
        total={saved.data?.total}
        onPageChange={setPage}
        onPageSizeChange={(size) => {
          setPageSize(size);
          setPage(1);
        }}
      />

      {needsSkill && (
        <SelectField
          label="Skill for the questions without a match"
          description={
            missingSkills.length
              ? `This position does not have: ${missingSkills.join(', ')}. Those questions will check the skill you choose.`
              : undefined
          }
          placeholder="Choose a skill"
          options={skills.map(({ id, name }) => ({ value: id, label: name }))}
          value={skillId}
          onValueChange={(value) => {
            setSkillId(value);
            add.reset();
          }}
          error={skillError ? { message: skillError } : undefined}
          disabled={add.isPending}
          required
        />
      )}

      {isFull && <p role="status">The test is full with these {countOf(maxPicked, 'question')}.</p>}
      {add.error && !skillError && (
        <Alert variant="destructive">
          <CircleAlertIcon aria-hidden />
          <AlertDescription>{add.error.message}</AlertDescription>
        </Alert>
      )}

      <ModalFooter isBusy={add.isPending}>
        <ModalCancel />
        <Button
          type="button"
          disabled={!picked.length || (needsSkill && !skillId) || add.isPending}
          aria-busy={add.isPending}
          onClick={() =>
            add.mutate(
              { step_id: stepId, ids: picked.map(({ id }) => id), ...(needsSkill && skillId && { skill_id: skillId }) },
              { onSuccess: () => onAdded(picked.length) },
            )
          }
        >
          {add.isPending && <LoaderCircleIcon aria-hidden className="animate-spin motion-reduce:animate-none" />}
          {add.isPending
            ? 'Adding…'
            : picked.length
              ? `Add ${countOf(picked.length, 'question')}`
              : 'Pick at least one question'}
        </Button>
      </ModalFooter>
    </div>
  );
}
