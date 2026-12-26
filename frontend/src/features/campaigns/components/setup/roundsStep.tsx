'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { ArrowDownIcon, ArrowUpIcon, PlusIcon, Trash2Icon } from 'lucide-react';
import { useState, type ReactNode } from 'react';
import { FormProvider, useController, useFieldArray, useFormContext, useFormState, useWatch } from 'react-hook-form';

import { ConfirmDialog } from '@/components/confirmDialog';
import { EmptyState } from '@/components/emptyState';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { TextField } from '@/components/form/textField';
import { TagsField } from '@/components/form/tagsField';
import { OptionCard } from '@/components/optionCard';
import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { FieldError, FieldLegend, FieldSet } from '@/components/ui/field';
import { stepLabels, type StepKind } from '@/lib/roundKind';

import { campaignsService } from '../../api/campaignsService';
import { useApprovePart } from '../../api/hooks/useApprovePart';
import { useSaveSteps } from '../../api/hooks/useSaveSteps';
import { joinWords, RUNNABLE_KINDS, STEP_ABOUT, SUBMIT_DISPLAY, toOpeningWords } from '../../display';
import {
  addDiscussionSkills,
  FULL_SHARE,
  getDiscussionRoundMinutes,
  getRoundTaskChange,
  MAX_AI_BACKGROUND,
  MAX_AI_TOPIC,
  MAX_ROUNDS,
  NEW_AI_DISCUSSION,
  roundsSchema,
  splitEvenly,
  toRoundsInput,
  toRoundsPayload,
  toRoundTaskInput,
  type RoundsInput,
  type RoundsOutput,
} from '../../schema';
import { STEP_KINDS, type PositionRounds, type Round, type Skill } from '../../types';
import { AiDiscussionFields } from './aiDiscussionFields';
import { AiGate, AskAi } from './askAi';
import { WithRounds, type PositionStepParts } from './positionParts';
import { RoundTaskFields } from './roundTaskFields';
import { showSaveProblem } from './saveProblem';
import { useSetupNavigation } from './setupContext';
import { OutdatedNotice, ReadyBadge, StepFooter, StepIntro } from './setupParts';
import { ShareTotal } from './shareTotal';
import { useSectionForm } from './useSectionForm';

const resolver = zodResolver(roundsSchema);
const ADD_LABELS: Record<StepKind, string> = {
  test: 'Add an online test',
  interview: 'Add an AI interview',
  work_task: 'Add a work task',
  group_discussion: 'Add a group discussion',
};

export function RoundsStep(parts: PositionStepParts) {
  return (
    <WithRounds {...parts}>
      {(plan) => (
        <AiGate campaignId={parts.campaign.id} job={plan.plan_job} title="AI is preparing the rounds">
          <RoundsForm {...parts} plan={plan} />
        </AiGate>
      )}
    </WithRounds>
  );
}

/** The team's rule: nothing is saved that could not be marked as ready. The server's rules, in these words. */
function findBlockedReason(rounds: RoundsOutput['rounds'], skills: readonly Skill[]): string | undefined {
  const total = rounds.reduce((sum, { weight }) => sum + weight, 0);
  // One round always counts for everything.
  if (rounds.length > 1 && total !== FULL_SHARE) return `The shares add up to ${total}%. Make them ${FULL_SHARE}%.`;
  const without = rounds.find(({ skill_ids }) => !skill_ids.length);
  if (without?.kind === 'group_discussion') return `Change "${without.name}" to a discussion with AI people first.`;
  if (without) return `Choose at least one skill for "${without.name}".`;
  const missing = skills.find(
    ({ id, need }) => need === 'required' && !rounds.some(({ skill_ids }) => skill_ids.includes(id)),
  );
  return missing && `Choose the required skill "${missing.name}" in a round.`;
}

const findTask = (saved: readonly Round[], id: string) => {
  const content = saved.find((round) => round.id === id)?.content;
  return content?.kind === 'work_task' ? content : null;
};

function RoundsForm({ campaign, position, setup, isReadOnly, plan }: PositionStepParts & { plan: PositionRounds }) {
  const { goNext, goTo } = useSetupNavigation();
  const saveSteps = useSaveSteps(campaign.id);
  const approve = useApprovePart(campaign.id);
  const jobId = position.job_id;
  const { form, isDirty, isSubmitting, isOutdated, loadLatest } = useSectionForm(
    resolver,
    toRoundsInput(
      position.steps,
      setup.skills,
      position.steps.map(({ id }) => findTask(plan.rounds, id)),
    ),
  );
  const approval = setup.approvals.find(({ part }) => part === 'steps');
  const isReady = isReadOnly || (!!approval && !isDirty);
  const hasRounds = position.steps.length > 0;
  const hints = [...(approval ? [] : plan.plan_problems), ...plan.publish_problems];

  const save = (markReady: boolean) =>
    form.handleSubmit(async (values) => {
      const rounds = addDiscussionSkills(values.rounds, setup.skills);
      const problem = findBlockedReason(rounds, setup.skills);
      if (problem) {
        form.setError('root.server', { type: 'server', message: `Not saved. ${problem}` });
        return;
      }
      try {
        if (isDirty) {
          const savedTasks = rounds.map(({ round_id }) => findTask(plan.rounds, round_id));
          const tasks = rounds.map(({ task }, index) => getRoundTaskChange(task, savedTasks[index], setup.skills));
          const saved = await saveSteps.mutateAsync({
            jobId,
            steps: toRoundsPayload({ rounds }),
            discussions: rounds.map(({ discussion }) => discussion),
            tasks,
          });
          const steps = saved.jobs.find((job) => job.job_id === jobId)?.steps ?? [];
          form.reset(
            toRoundsInput(
              steps,
              setup.skills,
              tasks.map((task, index) => task ?? savedTasks[index]),
            ),
          );
        }
        if (!markReady) return;
        await approve.mutateAsync({ part: 'steps', jobId });
        goNext();
      } catch (error) {
        const names = values.rounds.map((_, index) => `rounds.${index}.name` as const);
        showSaveProblem(error, names, form.setError, campaign.jobs);
      }
    })();

  if (!setup.skills.length) {
    return (
      <EmptyState
        title="Add skills first"
        description="Each round checks some of the skills."
        actions={
          <Button type="button" onClick={() => goTo('skills', jobId)}>
            Go to skills
          </Button>
        }
      />
    );
  }

  return (
    <>
      <StepIntro title="Rounds" badge={<ReadyBadge approval={isDirty ? null : approval} />}>
        What people do for this opening, in this order. Use 1 to {MAX_ROUNDS} rounds.
      </StepIntro>
      {!isDirty &&
        !isReadOnly &&
        (plan.skills_approved ? (
          <AskAi
            campaignId={campaign.id}
            title={hasRounds ? 'Want another plan?' : 'Let AI plan the rounds'}
            label={hasRounds ? 'Suggest again' : 'Suggest with AI'}
            ask={(replaceEdits) => campaignsService.suggestRounds(campaign.id, jobId, replaceEdits)}
            isAgain={hasRounds}
            loses="The rounds and their questions that you or your team changed are replaced. This cannot be undone."
            job={plan.plan_job}
          >
            AI chooses rounds that fit the skills. New rounds replace the ones below, with their content.
          </AskAi>
        ) : (
          <p className="rounded-lg bg-muted px-3.5 py-2.5">
            AI can plan the rounds after you mark the skills as ready.{' '}
            <Button type="button" variant="link" className="h-auto p-0" onClick={() => goTo('skills', jobId)}>
              Go to skills
            </Button>
          </p>
        ))}
      {!isDirty && hasRounds && hints.length > 0 && <Hints items={hints} />}
      {isOutdated && <OutdatedNotice onLoadLatest={loadLatest} />}
      <FormProvider {...form}>
        <form
          noValidate
          onSubmit={(event) => {
            event.preventDefault();
            void save(false);
          }}
        >
          <fieldset disabled={isReadOnly} className="min-w-0">
            <FormFields>
              <RoundRows skills={setup.skills} saved={plan.rounds} isReadOnly={isReadOnly} />
              <div className="mt-4 empty:hidden">
                <FormError />
              </div>
            </FormFields>
          </fieldset>
        </form>
      </FormProvider>
      <StepFooter
        label={isReady ? 'Continue' : 'Mark as ready and continue'}
        onContinue={() => (isReady ? goNext() : void save(true))}
        onSave={() => void save(false)}
        isBusy={isSubmitting}
        isDirty={isDirty}
      />
    </>
  );
}

/** What the API says about the saved rounds. */
export function Hints({ items }: { items: readonly string[] }) {
  return (
    <ul className="list-disc space-y-1 rounded-lg bg-warning py-3 pr-4 pl-9 text-warning-foreground">
      {items.map((item) => (
        <li key={item}>{toOpeningWords(item)}</li>
      ))}
    </ul>
  );
}

export function NotYetNote() {
  return (
    <p className="rounded-lg bg-warning px-3.5 py-2.5 text-warning-foreground">
      This round is for several candidates with each other, and they cannot take it yet. The opening cannot be finalised
      with it. Change it in Rounds to a discussion with AI people, or remove it.
    </p>
  );
}

type RoundRowsProps = { skills: Skill[]; saved: readonly Round[]; isReadOnly: boolean };

function RoundRows({ skills, saved, isReadOnly }: RoundRowsProps) {
  const { control, setValue } = useFormContext<RoundsInput>();
  const { fields, append, remove, move, update } = useFieldArray({ control, name: 'rounds' });
  const rounds = useWatch<RoundsInput, 'rounds'>({ name: 'rounds' });
  const withSkills = addDiscussionSkills(rounds, skills);
  const { errors } = useFormState<RoundsInput>();
  const [openIndex, setOpenIndex] = useState<number | null>(null);
  const [removing, setRemoving] = useState<number | null>(null);

  const splitShares = () =>
    splitEvenly(fields.length).forEach((share, index) =>
      setValue(`rounds.${index}.weight`, String(share), { shouldDirty: true, shouldValidate: true }),
    );
  const removeRound = (index: number) => {
    remove(index);
    setOpenIndex(null);
    // One round always counts for everything.
    if (fields.length === 2) setValue('rounds.0.weight', String(FULL_SHARE), { shouldDirty: true });
  };
  const addRound = (kind: StepKind) => {
    const isDiscussion = kind === 'group_discussion';
    append({
      round_id: '',
      // The API runs a discussion with AI people as the first part of an interview. Its own kind is for several
      // candidates with each other, which nobody can take yet.
      kind: isDiscussion ? 'interview' : kind,
      name: stepLabels[kind],
      reason: '',
      skill_ids: [],
      topics: [],
      minutes: '20',
      weight: fields.length ? '0' : String(FULL_SHARE),
      pass_mark: '50',
      discussion: isDiscussion ? NEW_AI_DISCUSSION : null,
      task: kind === 'work_task' ? toRoundTaskInput(null) : null,
    });
    setOpenIndex(fields.length);
  };
  /** Keeps the topic and the background. The group size and the scoring guide have no use with AI people. */
  const changeToAi = (index: number) => {
    const round = rounds[index];
    if (!round) return;
    const content = saved.find(({ id }) => id === round.round_id)?.content;
    const old = content?.kind === 'group_discussion' ? content : null;
    update(index, {
      ...round,
      kind: 'interview',
      discussion: {
        ...NEW_AI_DISCUSSION,
        topic: old?.topic.slice(0, MAX_AI_TOPIC) ?? '',
        brief: old?.background.slice(0, MAX_AI_BACKGROUND) ?? '',
      },
    });
    setOpenIndex(index);
  };
  const moveRound = (from: number, to: number) => {
    move(from, to);
    setOpenIndex(null);
  };

  return (
    <div className="flex flex-col gap-4">
      {fields.length > 1 && (
        <ShareTotal shares={rounds.map(({ weight }) => weight)} onSplit={isReadOnly ? undefined : splitShares} />
      )}
      {!fields.length && <p>No rounds yet. Let AI plan them, or add the first one yourself.</p>}
      <ol className="flex flex-col gap-3">
        {fields.map((field, index) => {
          const round = rounds[index] ?? field;
          const canRun = RUNNABLE_KINDS.includes(field.kind);
          // A field with a mistake must not stay hidden.
          const isOpen = canRun && (openIndex === index || !!errors.rounds?.[index]);
          const { skill_ids } = withSkills[index] ?? round;
          const names = skills.filter(({ id }) => skill_ids.includes(id)).map(({ name }) => name);
          const { discussion, task } = round;
          return (
            <li key={field.id}>
              <Panel as="div">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0 flex-1 basis-56 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="wrap-anywhere">
                        {index + 1}. {round.name || 'New round'}
                      </h3>
                      <Badge variant="secondary">{stepLabels[discussion ? 'group_discussion' : field.kind]}</Badge>
                    </div>
                    <p className="tabular-nums">
                      {discussion ? getDiscussionRoundMinutes(discussion) : round.minutes} min · {round.weight}% of the
                      score
                    </p>
                    <p className="wrap-anywhere text-muted-foreground">
                      {!canRun
                        ? 'Several candidates with each other'
                        : discussion
                          ? `${discussion.topic || 'Choose a topic'} · ${discussion.people} AI people`
                          : names.length
                            ? `Checks ${joinWords(names)}`
                            : 'Choose the skills that it checks'}
                    </p>
                    {task && (
                      <p className="text-muted-foreground">
                        {task.submit_as.length
                          ? `People hand in: ${task.submit_as.map((way) => SUBMIT_DISPLAY[way].label).join(', ')}`
                          : 'Not chosen yet how people hand it in'}
                      </p>
                    )}
                  </div>
                  {!isReadOnly && (
                    <div className="flex flex-wrap gap-2">
                      <Button
                        type="button"
                        variant="outline"
                        size="icon"
                        aria-label={`Move round ${index + 1} up`}
                        disabled={index === 0}
                        onClick={() => moveRound(index, index - 1)}
                      >
                        <ArrowUpIcon aria-hidden />
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        size="icon"
                        aria-label={`Move round ${index + 1} down`}
                        disabled={index === fields.length - 1}
                        onClick={() => moveRound(index, index + 1)}
                      >
                        <ArrowDownIcon aria-hidden />
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        size="icon"
                        aria-label={`Remove round ${index + 1}`}
                        onClick={() => (field.round_id ? setRemoving(index) : removeRound(index))}
                      >
                        <Trash2Icon aria-hidden />
                      </Button>
                      {canRun && (
                        <Button
                          type="button"
                          variant="outline"
                          aria-expanded={isOpen}
                          onClick={() => setOpenIndex(openIndex === index ? null : index)}
                        >
                          {isOpen ? 'Done' : 'Change'}
                          <span className="sr-only"> round {index + 1}</span>
                        </Button>
                      )}
                    </div>
                  )}
                </div>
                {!canRun && <NotYetNote />}
                {!canRun && !isReadOnly && (
                  <Button type="button" className="self-start" onClick={() => changeToAi(index)}>
                    Use AI people instead
                  </Button>
                )}
                {isOpen && (
                  <RoundFields
                    index={index}
                    skills={skills}
                    hasShare={fields.length > 1}
                    reason={field.reason}
                    task={task && <RoundTaskFields index={index} saved={findTask(saved, round.round_id)} />}
                  >
                    {discussion && (
                      <AiDiscussionFields
                        index={index}
                        hasShare={fields.length > 1}
                        interviewMinutes={discussion.interview_minutes}
                        skillNames={names}
                      />
                    )}
                  </RoundFields>
                )}
              </Panel>
            </li>
          );
        })}
      </ol>
      <FieldError errors={[errors.rounds?.root ?? (Array.isArray(errors.rounds) ? undefined : errors.rounds)]} />
      {!isReadOnly && fields.length < MAX_ROUNDS && (
        <div className="flex flex-wrap gap-3">
          {STEP_KINDS.map((kind) => (
            <Button key={kind} type="button" variant="outline" title={STEP_ABOUT[kind]} onClick={() => addRound(kind)}>
              <PlusIcon aria-hidden />
              {ADD_LABELS[kind]}
            </Button>
          ))}
        </div>
      )}
      <ConfirmDialog
        open={removing !== null}
        onOpenChange={(open) => !open && setRemoving(null)}
        title="Remove this round?"
        description="When you save, its questions and content are removed too."
        confirmLabel="Remove round"
        onConfirm={() => {
          if (removing !== null) removeRound(removing);
          setRemoving(null);
        }}
      />
    </div>
  );
}

type RoundFieldsProps = {
  index: number;
  skills: Skill[];
  hasShare: boolean;
  reason: string;
  /** What only a work task has. */
  task: ReactNode;
  /** Shown instead of the skills, times and topics. */
  children?: ReactNode;
};

function RoundFields({ index, reason, task, children, ...props }: RoundFieldsProps) {
  return (
    <div className="flex animate-in flex-col gap-4 border-t pt-4 duration-200 fade-in motion-reduce:animate-none">
      {reason && <p className="text-muted-foreground">Why AI suggests it: {reason}</p>}
      <TextField<RoundsInput>
        name={`rounds.${index}.name`}
        label="Name of the round"
        autoComplete="off"
        maxLength={120}
        required
      />
      {task}
      {children || <SkillRoundFields index={index} {...props} />}
    </div>
  );
}

function SkillRoundFields({ index, skills, hasShare }: Pick<RoundFieldsProps, 'index' | 'skills' | 'hasShare'>) {
  const { field } = useController<RoundsInput, `rounds.${number}.skill_ids`>({ name: `rounds.${index}.skill_ids` });
  return (
    <>
      <FieldSet>
        <FieldLegend>Skills that it checks</FieldLegend>
        <div className="grid gap-2 sm:grid-cols-2">
          {skills.map(({ id, name, need }) => (
            <OptionCard
              key={id}
              checked={field.value.includes(id)}
              description={need === 'required' ? 'Must have' : undefined}
              onChange={(event) =>
                field.onChange(event.target.checked ? [...field.value, id] : field.value.filter((item) => item !== id))
              }
            >
              {name}
            </OptionCard>
          ))}
        </div>
      </FieldSet>
      <div className="grid items-start gap-4 sm:grid-cols-3">
        <TextField<RoundsInput>
          name={`rounds.${index}.minutes`}
          label="Time, in minutes"
          inputMode="numeric"
          autoComplete="off"
          required
        />
        {hasShare && (
          <TextField<RoundsInput>
            name={`rounds.${index}.weight`}
            label="Share of the score, %"
            inputMode="numeric"
            autoComplete="off"
            required
          />
        )}
        <TextField<RoundsInput>
          name={`rounds.${index}.pass_mark`}
          label="Pass mark, %"
          description="Only a label. It never rejects anyone."
          inputMode="numeric"
          autoComplete="off"
          required
        />
      </div>
      <TagsField<RoundsInput>
        name={`rounds.${index}.topics`}
        label="Topics (optional)"
        placeholder="Pricing, discounts"
        description="Press Enter after each one."
      />
    </>
  );
}
