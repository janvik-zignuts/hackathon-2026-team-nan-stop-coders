'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { PlusIcon, Trash2Icon } from 'lucide-react';
import { useState } from 'react';
import { FormProvider, useFieldArray, useFormContext, useWatch } from 'react-hook-form';

import { ConfirmDialog } from '@/components/confirmDialog';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { Note } from '@/components/note';
import { Button } from '@/components/ui/button';

import { campaignsService } from '../../api/campaignsService';
import { useApprovePart } from '../../api/hooks/useApprovePart';
import { useSaveSkills } from '../../api/hooks/useSaveSkills';
import { PROOF_LABELS } from '../../display';
import {
  FULL_SHARE,
  hasPositionDetails,
  MAX_SKILLS,
  MIN_DESCRIPTION,
  skillsSchema,
  splitEvenly,
  toSkillsInput,
  toSkillsPayload,
  type SkillsInput,
} from '../../schema';
import { canAskAi } from '../../setupSteps';
import { PROOFS } from '../../types';
import { showSaveProblem } from './saveProblem';
import { useSetupNavigation } from './setupContext';
import { OutdatedNotice, ReadyBadge, StepFooter, StepIntro } from './setupParts';
import type { PositionStepParts } from './positionParts';
import { AiGate, AskAi } from './askAi';
import { ShareTotal } from './shareTotal';
import { TagsField } from './tagsField';
import { useSectionForm } from './useSectionForm';

const resolver = zodResolver(skillsSchema);

const NEED_OPTIONS = [
  { value: 'required', label: 'Must have' },
  { value: 'preferred', label: 'Nice to have' },
];
const PROOF_OPTIONS = [
  { value: '', label: 'Not chosen' },
  ...PROOFS.map((value) => ({ value, label: PROOF_LABELS[value] })),
];
const NEW_SKILL: SkillsInput['skills'][number] = {
  skill_id: '',
  name: '',
  need: 'required',
  weight: '0',
  reason: '',
  topics: [],
  proof: '',
  score_guide: { low: '', middle: '', high: '' },
};

export function SkillsStep(parts: PositionStepParts) {
  const { campaign, setup } = parts;
  return (
    <AiGate campaignId={campaign.id} job={setup.suggestion_job} title="AI is preparing the skills">
      <SkillsForm {...parts} />
    </AiGate>
  );
}

function SkillsForm({ campaign, position, setup, isReadOnly }: PositionStepParts) {
  const { goNext, goTo } = useSetupNavigation();
  const saveSkills = useSaveSkills(campaign.id);
  const approve = useApprovePart(campaign.id);
  const { form, isDirty, isSubmitting, isOutdated, loadLatest } = useSectionForm(resolver, toSkillsInput(setup.skills));
  const jobId = position.job_id;
  const approval = setup.approvals.find(({ part }) => part === 'skills');
  const isReady = isReadOnly || (!!approval && !isDirty);

  const save = (markReady: boolean) =>
    form.handleSubmit(async (values) => {
      const total = values.skills.reduce((sum, { weight }) => sum + weight, 0);
      // The team's rule: nothing is saved that could not be marked as ready.
      if (!values.skills.length || total !== FULL_SHARE) {
        const message = values.skills.length
          ? `Not saved. The shares add up to ${total}%. Make them ${FULL_SHARE}%.`
          : 'Not saved. Add at least one skill first.';
        form.setError('root.server', { type: 'server', message });
        return;
      }
      try {
        if (isDirty) {
          const saved = await saveSkills.mutateAsync({ jobId, skills: toSkillsPayload(values) });
          form.reset(toSkillsInput(saved.setup?.jobs.find((job) => job.job_id === jobId)?.skills ?? []));
        }
        if (!markReady) return;
        await approve.mutateAsync({ part: 'skills', jobId });
        goNext();
      } catch (error) {
        const names = values.skills.map((_, index) => `skills.${index}.name` as const);
        showSaveProblem(error, names, form.setError, campaign.jobs);
      }
    })();

  return (
    <>
      <StepIntro title="Skills" badge={<ReadyBadge approval={isDirty ? null : approval} />}>
        What do you want to check for this position? The shares say how much each skill counts.
      </StepIntro>
      {!isDirty &&
        canAskAi(campaign, position, setup) &&
        (hasPositionDetails(position) ? (
          <AskAi
            campaignId={campaign.id}
            title={setup.skills.length ? 'Want a new draft?' : 'Let AI prepare the skills'}
            label={setup.skills.length ? 'Suggest again' : 'Suggest with AI'}
            ask={(replaceEdits) => campaignsService.suggestSkills(campaign.id, jobId, replaceEdits)}
            isAgain={setup.skills.length > 0}
            loses="The skills that you or your team changed are replaced by a new draft. This cannot be undone."
            job={setup.suggestion_job}
          >
            AI reads the job description and drafts the skills. You check everything before anyone sees it.
          </AskAi>
        ) : (
          <Note>
            AI can prepare the skills once the position has a title and a job description of {MIN_DESCRIPTION}{' '}
            characters or more.{' '}
            <Button type="button" variant="link" className="h-auto p-0" onClick={() => goTo('details')}>
              Add them
            </Button>
          </Note>
        ))}
      {setup.suggestions_simulated && setup.skills.length > 0 && (
        <p className="rounded-lg bg-muted px-3.5 py-2.5">
          This draft comes from ready-made examples, not from your job description. Check it well.
        </p>
      )}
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
              <SkillRows isLocked={isReadOnly} />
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

function SkillRows({ isLocked }: { isLocked: boolean }) {
  const { control, setValue, getValues } = useFormContext<SkillsInput>();
  const { fields, append, remove } = useFieldArray({ control, name: 'skills' });
  const [removing, setRemoving] = useState<number | null>(null);

  const splitShares = () => {
    const shares = splitEvenly(getValues('skills').length);
    shares.forEach((share, index) =>
      setValue(`skills.${index}.weight`, String(share), { shouldDirty: true, shouldValidate: true }),
    );
  };

  return (
    <div className="flex flex-col gap-4">
      {fields.length > 0 && <SkillShares onSplit={isLocked ? undefined : splitShares} />}
      <ul className="flex flex-col gap-3">
        {fields.map((field, index) => (
          <li key={field.id} className="flex flex-col gap-4 rounded-lg border p-4">
            <div className="grid items-start gap-4 sm:grid-cols-[minmax(0,1fr)_11rem_6.5rem]">
              <TextField<SkillsInput>
                name={`skills.${index}.name`}
                label="Skill"
                autoComplete="off"
                maxLength={120}
                required
              />
              <SelectField<SkillsInput>
                name={`skills.${index}.need`}
                label="Importance"
                options={NEED_OPTIONS}
                disabled={isLocked}
              />
              <TextField<SkillsInput>
                name={`skills.${index}.weight`}
                label="Share, %"
                inputMode="numeric"
                autoComplete="off"
                required
              />
            </div>
            {field.reason && <p className="text-muted-foreground">Why AI suggests it: {field.reason}</p>}
            <div className="flex flex-wrap items-start justify-between gap-3">
              <details className="min-w-0 flex-1 basis-64">
                <summary className="w-fit cursor-pointer py-2.5 font-bold text-primary underline underline-offset-4">
                  Topics and what a good answer looks like
                </summary>
                <div className="flex flex-col gap-4 pt-2">
                  <TagsField<SkillsInput>
                    name={`skills.${index}.topics`}
                    label="Topics (optional)"
                    placeholder="Pricing, discounts"
                    description="What the skill covers. Press Enter after each one."
                    disabled={isLocked}
                  />
                  <SelectField<SkillsInput>
                    name={`skills.${index}.proof`}
                    label="How can someone show it?"
                    description="AI uses this to choose the kind of round."
                    options={PROOF_OPTIONS}
                    disabled={isLocked}
                  />
                  <TextAreaField<SkillsInput>
                    name={`skills.${index}.score_guide.low`}
                    label="A low score means"
                    rows={2}
                  />
                  <TextAreaField<SkillsInput>
                    name={`skills.${index}.score_guide.middle`}
                    label="A middle score means"
                    rows={2}
                  />
                  <TextAreaField<SkillsInput>
                    name={`skills.${index}.score_guide.high`}
                    label="A high score means"
                    rows={2}
                  />
                </div>
              </details>
              {!isLocked && (
                <Button
                  type="button"
                  variant="ghost"
                  className="text-destructive hover:text-destructive"
                  onClick={() => (field.skill_id ? setRemoving(index) : remove(index))}
                >
                  <Trash2Icon aria-hidden />
                  Remove
                  <span className="sr-only"> skill {index + 1}</span>
                </Button>
              )}
            </div>
          </li>
        ))}
      </ul>
      {!isLocked && fields.length < MAX_SKILLS && (
        <Button
          type="button"
          variant="outline"
          className="self-start"
          // The first skill counts for everything until there is another one.
          onClick={() => append({ ...NEW_SKILL, weight: fields.length ? '0' : String(FULL_SHARE) })}
        >
          <PlusIcon aria-hidden />
          Add a skill
        </Button>
      )}
      <ConfirmDialog
        open={removing !== null}
        onOpenChange={(open) => !open && setRemoving(null)}
        title="Remove this skill?"
        description="When you save, its questions are removed too, and the rounds that use it need a new check."
        confirmLabel="Remove skill"
        onConfirm={() => {
          if (removing !== null) remove(removing);
          setRemoving(null);
        }}
      />
    </div>
  );
}

function SkillShares({ onSplit }: { onSplit?: () => void }) {
  const skills = useWatch<SkillsInput, 'skills'>({ name: 'skills' });
  return <ShareTotal shares={skills.map(({ weight }) => weight)} onSplit={onSplit} />;
}
