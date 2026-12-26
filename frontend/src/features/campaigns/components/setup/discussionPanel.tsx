'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useState } from 'react';
import { FormProvider, useFormContext, useFormState } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { Modal } from '@/components/modal';
import { TextInput } from '@/components/textInput';
import { Button } from '@/components/ui/button';

import { useApproveRound, useSaveContent } from '../../api/hooks/useChangeRounds';
import {
  discussionSchema,
  FULL_SHARE,
  MAX_BACKGROUND,
  MAX_DISCUSSION_TOPIC,
  toDiscussionContent,
  toDiscussionInput,
  type DiscussionInput,
} from '../../schema';
import type { DiscussionTopic, Round } from '../../types';
import { DiscussionTopicPicker } from './discussionTopicPicker';
import type { PositionStepParts } from './positionParts';
import { showSaveProblem } from './saveProblem';
import { ScoringGuide } from './scoringGuide';
import { OutdatedNotice, StepFooter } from './setupParts';
import { useSectionForm } from './useSectionForm';

const resolver = zodResolver(discussionSchema);

type DiscussionPanelProps = PositionStepParts & {
  round: Round;
  /** After the round was marked as ready. */
  onContinue: () => void;
};

/** What a group of candidates discusses, how many join and how each person is scored. */
export function DiscussionPanel({ campaign, setup, isReadOnly, round, onContinue }: DiscussionPanelProps) {
  const { id: stepId, approved_at } = round;
  const saved = round.content?.kind === 'group_discussion' ? round.content : null;
  const saveContent = useSaveContent(campaign.id, stepId);
  const approve = useApproveRound(campaign.id);
  // Only the skills of this round, which are the ones it is scored on.
  const chosen = setup.skills.filter(({ id }) => round.skill_ids.includes(id));
  // Without a choice, the round is about every skill
  const skills = chosen.length ? chosen : setup.skills;
  const { form, isDirty, isSubmitting, isOutdated, loadLatest } = useSectionForm(
    resolver,
    toDiscussionInput(saved, skills),
  );
  const isReady = isReadOnly || (!!approved_at && !isDirty);

  const save = (markReady: boolean) =>
    form.handleSubmit(async (values) => {
      const total = values.criteria.reduce((sum, { marks }) => sum + marks, 0);
      if (markReady && total !== FULL_SHARE) {
        const message = `The marks of the scoring guide add up to ${total}. Make them ${FULL_SHARE} first.`;
        form.setError('root.server', { type: 'server', message });
        return;
      }
      try {
        if (isDirty || !saved) {
          const { rounds } = await saveContent.mutateAsync(toDiscussionContent(values));
          const content = rounds.find(({ id }) => id === stepId)?.content;
          form.reset(toDiscussionInput(content?.kind === 'group_discussion' ? content : null, skills));
        }
        if (!markReady) return;
        await approve.mutateAsync(stepId);
        onContinue();
      } catch (error) {
        const fields = ['topic', 'background', 'min_people', 'max_people', 'criteria'] as const;
        showSaveProblem(error, fields, form.setError, campaign.jobs);
      }
    })();

  return (
    <>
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
              <div className="flex flex-col gap-6">
                <TopicFields isReadOnly={isReadOnly} />
                <GroupSizeFields />
                <ScoringGuide skills={skills} isReadOnly={isReadOnly} />
                <FormError />
              </div>
            </FormFields>
          </fieldset>
        </form>
      </FormProvider>
      <StepFooter
        label={isReady ? 'Continue' : 'Mark as ready and continue'}
        onContinue={() => (isReady ? onContinue() : void save(true))}
        onSave={() => void save(false)}
        isBusy={isSubmitting}
        isDirty={isDirty}
      />
    </>
  );
}

function TopicFields({ isReadOnly }: { isReadOnly: boolean }) {
  const { setValue } = useFormContext<DiscussionInput>();
  const [isChoosing, setIsChoosing] = useState(false);

  const choose = ({ title, description }: DiscussionTopic) => {
    const options = { shouldDirty: true, shouldValidate: true };
    setValue('topic', title, options);
    // Some topics have no background. Then what is written stays.
    if (description) setValue('background', description, options);
    setIsChoosing(false);
  };

  return (
    <>
      <div className="flex flex-col gap-3">
        <TextField<DiscussionInput>
          name="topic"
          label="Topic"
          description="The question that the group discusses."
          autoComplete="off"
          maxLength={MAX_DISCUSSION_TOPIC}
          required
        />
        {!isReadOnly && (
          <Button type="button" variant="outline" className="self-start" onClick={() => setIsChoosing(true)}>
            Choose from the topic list
          </Button>
        )}
      </div>
      <TextAreaField<DiscussionInput>
        name="background"
        label="Background"
        description="Everyone reads this before the discussion starts."
        rows={5}
        maxLength={MAX_BACKGROUND}
        required
      />
      <Modal
        open={isChoosing}
        onOpenChange={setIsChoosing}
        size="lg"
        title="Choose a topic"
        description="It replaces the topic and the background that are written now. You can change both afterwards."
      >
        <DiscussionTopicPicker onChoose={choose} />
      </Modal>
    </>
  );
}

function GroupSizeFields() {
  const { register } = useFormContext<DiscussionInput>();
  const { errors } = useFormState<DiscussionInput>({ name: ['min_people', 'max_people'] });
  return (
    <div className="grid items-start gap-4 sm:grid-cols-2">
      <TextInput
        // The rule that compares both sizes shows on the largest one, so it is checked again from here.
        {...register('min_people', { deps: 'max_people' })}
        label="Smallest group"
        description="From 3 to 12 people."
        inputMode="numeric"
        autoComplete="off"
        required
        error={errors.min_people}
      />
      <TextField<DiscussionInput>
        name="max_people"
        label="Largest group"
        description="From 3 to 12 people."
        inputMode="numeric"
        autoComplete="off"
        required
      />
    </div>
  );
}
