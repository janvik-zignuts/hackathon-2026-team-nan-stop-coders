'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { PlusIcon, Trash2Icon } from 'lucide-react';
import { useState } from 'react';
import { FormProvider, useFieldArray, useForm, useWatch, type Path } from 'react-hook-form';

import { ConfirmDialog } from '@/components/confirmDialog';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { useSaveSkills } from '../../api/hooks/useSaveSkills';
import { applyApiErrors } from '../../formErrors';
import { skillsSchema, type SkillsInput } from '../../schema';
import { isSuggested } from '../../suggested';
import type { Campaign, JobSetup, Skill, Setup } from '../../types';
import { ApprovalBar } from './approvalBar';
import { useUnsavedChanges } from './unsavedChanges';

const NEEDS = [
  { value: 'required', label: 'Required' },
  { value: 'preferred', label: 'Preferred' },
];

const toValues = (skills: Skill[]): SkillsInput => ({
  skills: skills.map(({ id, name, need, weight }) => ({ skillId: id, name, need, weight: String(weight) })),
});

/** Why these skills cannot be saved or approved yet. */
function findBlockedReason(count: number, total: number) {
  if (!count) return 'Add at least one skill.';
  return total === 100 ? undefined : `The shares must total 100. Now they total ${total}.`;
}
const sumWeights = (skills: SkillsInput['skills']) =>
  skills.reduce((sum, skill) => sum + (Number(skill.weight) || 0), 0);

export function SkillsForm({ campaign, setup, job }: { campaign: Campaign; setup: Setup; job: JobSetup }) {
  const form = useForm<SkillsInput>({
    resolver: zodResolver(skillsSchema),
    mode: 'all',
    defaultValues: toValues(job.skills),
  });
  const rows = useFieldArray({ control: form.control, name: 'skills' });
  const values = useWatch({ control: form.control, name: 'skills' });
  const total = sumWeights(values);
  const { isDirty } = form.formState;
  const needsReview = isSuggested(job);
  const save = useSaveSkills(campaign.id, job.job_id, setup.updated_at, !needsReview);
  /** Waiting for a yes: removing a saved skill removes its questions too. */
  const [removing, setRemoving] = useState<SkillsInput | null>(null);
  useUnsavedChanges(isDirty, () => ['skills']);

  const send = async (input: SkillsInput) => {
    setRemoving(null);
    try {
      await save.mutateAsync(
        input.skills.map(({ skillId, name, need, weight }) => ({
          ...(skillId && { id: skillId }),
          name,
          need,
          weight: Number(weight),
        })),
      );
      form.reset(input);
      notify.success('Skills saved.');
    } catch (error) {
      const names: Record<string, Path<SkillsInput>> = {};
      input.skills.forEach((_, index) => {
        for (const field of ['name', 'need', 'weight'] as const) {
          names[`skills.${index}.${field}`] = `skills.${index}.${field}`;
        }
      });
      applyApiErrors(error, names, form.setError);
    }
  };

  const submit = (input: SkillsInput) => {
    const problem = findBlockedReason(input.skills.length, sumWeights(input.skills));
    if (problem) return form.setError('root.server', { type: 'custom', message: `Not saved. ${problem}` });
    const kept = new Set(input.skills.map((skill) => skill.skillId));
    if (job.skills.some((skill) => !kept.has(skill.id))) return setRemoving(input);
    return send(input);
  };

  return (
    <Panel aria-labelledby="skills-title">
      <h2 id="skills-title">Skills</h2>
      <p>
        What you test people on. <strong>Need</strong> says whether a skill is a must or nice to have.{' '}
        <strong>Share</strong> is how much it counts in the score, and all shares together make 100.
      </p>
      <FormProvider {...form}>
        <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
          <FormFields>
            <div className="flex flex-col gap-4">
              {rows.fields.map((row, index) => (
                <div
                  key={row.id}
                  className="grid grid-cols-2 items-start gap-3 rounded-lg border p-3 sm:grid-cols-[minmax(0,1fr)_10rem_6rem_auto]"
                >
                  <div className="col-span-2 min-w-0 sm:col-span-1">
                    <TextField<SkillsInput>
                      name={`skills.${index}.name`}
                      label="Skill"
                      required
                      readOnly={job.is_locked}
                      description={job.skills.find((skill) => skill.id === row.skillId)?.reason || undefined}
                    />
                  </div>
                  <SelectField<SkillsInput>
                    name={`skills.${index}.need`}
                    label="Need"
                    required
                    options={NEEDS}
                    disabled={job.is_locked}
                  />
                  <TextField<SkillsInput>
                    name={`skills.${index}.weight`}
                    inputMode="numeric"
                    label="Share %"
                    required
                    readOnly={job.is_locked}
                  />
                  {!job.is_locked && (
                    <Button
                      type="button"
                      variant="ghost"
                      className="col-span-2 sm:col-span-1 sm:mt-7"
                      onClick={() => rows.remove(index)}
                    >
                      <Trash2Icon aria-hidden />
                      <span className="sm:sr-only">Remove skill {values[index]?.name}</span>
                    </Button>
                  )}
                </div>
              ))}
              {!rows.fields.length && <p className="text-muted-foreground">No skills yet. Suggest them or add one.</p>}
              <p role="status" className={total === 100 ? 'text-success-foreground' : 'text-destructive'}>
                Total: {total} of 100
                {total > 100 && `. Lower the shares by ${total - 100}.`}
                {total < 100 && `. Add ${100 - total} more.`}
              </p>
              <FormError />
              {!job.is_locked && (
                <div className="flex flex-wrap gap-3">
                  <Button
                    type="button"
                    variant="outline"
                    className="max-sm:w-full"
                    disabled={rows.fields.length >= 20}
                    onClick={() => rows.append({ skillId: '', name: '', need: 'required', weight: '0' })}
                  >
                    <PlusIcon aria-hidden />
                    Add a skill
                  </Button>
                  <SubmitButton pendingLabel="Saving…" variant="outline" className="max-sm:w-full">
                    Save skills
                  </SubmitButton>
                </div>
              )}
            </div>
          </FormFields>
        </form>
      </FormProvider>
      <ApprovalBar
        campaignId={campaign.id}
        part="skills"
        jobId={job.job_id}
        approval={job.approvals.find((approval) => approval.part === 'skills')}
        updatedAt={setup.updated_at}
        isDirty={isDirty}
        isLocked={job.is_locked}
        needsReview={needsReview}
        saveLabel="Save skills"
        blockedReason={findBlockedReason(job.skills.length, total)}
      />
      <ConfirmDialog
        open={!!removing}
        onOpenChange={(open) => !open && setRemoving(null)}
        title="Remove skills?"
        description="The questions written for a removed skill are deleted too."
        confirmLabel="Save and remove"
        onConfirm={() => removing && void form.handleSubmit(() => send(removing))()}
      />
    </Panel>
  );
}
