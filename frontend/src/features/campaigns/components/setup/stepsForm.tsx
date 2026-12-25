'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm, useFormState, useWatch } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { OptionCard } from '@/components/optionCard';
import { Panel } from '@/components/panel';
import { FieldError } from '@/components/ui/field';
import { notify } from '@/lib/notify';

import { useSaveSteps } from '../../api/hooks/useSaveSteps';
import { stepLabels } from '../../display';
import { applyApiErrors } from '../../formErrors';
import { stepsSchema, type StepsInput } from '../../schema';
import { isSuggested } from '../../suggested';
import type { Campaign, CampaignJob, JobSetup, Setup, Skill, Step, StepKind } from '../../types';
import { ApprovalBar } from './approvalBar';
import { useUnsavedChanges } from './unsavedChanges';

// The online test always comes first.
const KINDS: readonly StepKind[] = ['test', 'interview'];

function toRow(steps: Step[], kind: StepKind, skills: Skill[]) {
  const step = steps.find((item) => item.kind === kind);
  return {
    isOn: !!step,
    // In the order of the checkboxes, or the form would look changed.
    skillIds: skills.filter(({ id }) => step?.skill_ids?.includes(id)).map(({ id }) => id),
    minutes: String(step?.minutes ?? 30),
    weight: String(step?.weight ?? 0),
    passMark: String(step?.pass_mark ?? 50),
  };
}

/** The chosen skills this job still has. Saved ones keep their order: a new order would undo the step's approval. */
function toSkillIds(chosen: string[], saved: string[], skills: Skill[]) {
  const known = chosen.filter((id) => skills.some((skill) => skill.id === id));
  return [...saved.filter((id) => known.includes(id)), ...known.filter((id) => !saved.includes(id))];
}

/** One step is the whole score. */
const getTotal = ({ test, interview }: StepsInput) =>
  test.isOn && interview.isOn ? (Number(test.weight) || 0) + (Number(interview.weight) || 0) : 100;

/** Why these steps cannot be saved or approved yet: the server's rules, in the words of this screen. */
function findBlockedReason(values: StepsInput, skills: Skill[]) {
  const chosen = KINDS.filter((kind) => values[kind].isOn);
  const total = getTotal(values);
  if (!chosen.length) return 'Choose at least one step.';
  if (total !== 100) return `The shares must total 100. Now they total ${total}.`;
  if (!skills.length) return 'Add and save the skills first. Then choose which step checks each one.';
  const without = chosen.find((kind) => !skills.some(({ id }) => values[kind].skillIds.includes(id)));
  if (without) return `Choose at least one skill for "${stepLabels[without]}".`;
  const missing = skills.find(
    ({ id, need }) => need === 'required' && !chosen.some((kind) => values[kind].skillIds.includes(id)),
  );
  return missing && `Choose the required skill "${missing.name}" in a step.`;
}

type StepsFormProps = { campaign: Campaign; setup: Setup; job: JobSetup; steps: CampaignJob['steps'] };

export function StepsForm({ campaign, setup, job, steps }: StepsFormProps) {
  const form = useForm<StepsInput>({
    resolver: zodResolver(stepsSchema),
    mode: 'all',
    defaultValues: { test: toRow(steps, 'test', job.skills), interview: toRow(steps, 'interview', job.skills) },
  });
  // Every value has a default, so none is missing: the watch's type only allows for it.
  const values = useWatch({ control: form.control }) as StepsInput;
  const { isDirty } = form.formState;
  const isBoth = values.test.isOn && values.interview.isOn;
  const total = getTotal(values);
  const needsReview = isSuggested(job);
  const save = useSaveSteps(campaign.id, job.job_id, setup.updated_at, !needsReview);
  useUnsavedChanges(isDirty, () => ['hiring steps']);

  const submit = async (input: StepsInput) => {
    const problem = findBlockedReason(input, job.skills);
    if (problem) return form.setError('root.server', { type: 'custom', message: `Not saved. ${problem}` });
    const chosen = KINDS.filter((kind) => input[kind].isOn);
    try {
      await save.mutateAsync(
        chosen.map((kind) => ({
          kind,
          skill_ids: toSkillIds(
            input[kind].skillIds,
            steps.find((step) => step.kind === kind)?.skill_ids ?? [],
            job.skills,
          ),
          minutes: Number(input[kind].minutes),
          weight: chosen.length === 1 ? 100 : Number(input[kind].weight),
          pass_mark: Number(input[kind].passMark),
        })),
      );
      form.reset(input);
      notify.success('Steps saved.');
    } catch (error) {
      applyApiErrors(error, {}, form.setError);
    }
  };

  return (
    <Panel aria-labelledby="steps-title">
      <h2 id="steps-title">Hiring steps</h2>
      <p>
        What people do for this job. <strong>Share of score</strong> is how much a step counts, and the shares together
        make 100. Every required skill must be checked in a step. <strong>Pass mark</strong> only labels people below
        it. No one is rejected automatically.
      </p>
      <FormProvider {...form}>
        <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
          <FormFields>
            <div className="flex flex-col gap-4">
              {KINDS.map((kind) => (
                <fieldset key={kind} className="flex min-w-0 flex-col gap-3 rounded-lg border p-3">
                  <legend className="sr-only">{stepLabels[kind]}</legend>
                  <OptionCard {...form.register(`${kind}.isOn`)} disabled={job.is_locked}>
                    {stepLabels[kind]}
                  </OptionCard>
                  {values[kind].isOn && !!job.skills.length && (
                    <fieldset className="min-w-0">
                      <legend className="mb-2 font-bold">Skills this step checks</legend>
                      <div className="grid grid-cols-[repeat(auto-fit,minmax(min(14rem,100%),1fr))] gap-3">
                        {job.skills.map((skill) => (
                          <OptionCard
                            key={skill.id}
                            value={skill.id}
                            disabled={job.is_locked}
                            description={skill.need === 'required' ? 'Required' : 'Preferred'}
                            {...form.register(`${kind}.skillIds`)}
                          >
                            {skill.name}
                          </OptionCard>
                        ))}
                      </div>
                    </fieldset>
                  )}
                  {values[kind].isOn && (
                    <div className="grid grid-cols-[repeat(auto-fit,minmax(min(9rem,100%),1fr))] items-start gap-3">
                      <TextField<StepsInput>
                        name={`${kind}.minutes`}
                        inputMode="numeric"
                        label="Minutes"
                        required
                        readOnly={job.is_locked}
                      />
                      {isBoth && (
                        <TextField<StepsInput>
                          name={`${kind}.weight`}
                          inputMode="numeric"
                          label="Share of score %"
                          required
                          readOnly={job.is_locked}
                        />
                      )}
                      <TextField<StepsInput>
                        name={`${kind}.passMark`}
                        inputMode="numeric"
                        label="Pass mark"
                        required
                        readOnly={job.is_locked}
                      />
                    </div>
                  )}
                </fieldset>
              ))}
              <KeepOneError />
              <p role="status" className={total === 100 ? 'text-success-foreground' : 'text-destructive'}>
                Total: {total} of 100
              </p>
              <FormError />
              {!job.is_locked && (
                <SubmitButton pendingLabel="Saving…" variant="outline" className="self-start max-sm:w-full">
                  Save steps
                </SubmitButton>
              )}
            </div>
          </FormFields>
        </form>
      </FormProvider>
      <ApprovalBar
        campaignId={campaign.id}
        part="steps"
        jobId={job.job_id}
        approval={job.approvals.find((approval) => approval.part === 'steps')}
        updatedAt={setup.updated_at}
        isDirty={isDirty}
        isLocked={job.is_locked}
        needsReview={needsReview}
        saveLabel="Save steps"
        blockedReason={findBlockedReason(values, job.skills)}
      />
    </Panel>
  );
}

function KeepOneError() {
  const { errors } = useFormState<StepsInput>();
  return <FieldError errors={[errors.interview?.isOn]} />;
}
