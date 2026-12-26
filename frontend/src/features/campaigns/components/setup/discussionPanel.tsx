'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';

import { useApproveRound, useSaveContent } from '../../api/hooks/useChangeRounds';
import { discussionFormSchema, findContent, getDiscussionChange, toDiscussionInput } from '../../schema';
import type { Round } from '../../types';
import { AiDiscussionFields } from './aiDiscussionFields';
import type { PositionStepParts } from './positionParts';
import { showSaveProblem } from './saveProblem';
import { OutdatedNotice, StepFooter } from './setupParts';
import { useSectionForm } from './useSectionForm';

const resolver = zodResolver(discussionFormSchema);
const toInput = ({ content }: Pick<Round, 'content'>) => ({
  discussion: toDiscussionInput(findContent(content, 'group_discussion')),
});

type DiscussionPanelProps = Pick<PositionStepParts, 'campaign' | 'isReadOnly'> & {
  round: Round;
  /** After the round was marked as ready. */
  onContinue: () => void;
};

/** What the candidate discusses and with whom. It takes the place of the questions of other rounds. */
export function DiscussionPanel({ campaign, isReadOnly, round, onContinue }: DiscussionPanelProps) {
  const { id: stepId, approved_at } = round;
  const saveContent = useSaveContent(campaign.id, stepId);
  const approve = useApproveRound(campaign.id);
  const { form, isDirty, isSubmitting, isOutdated, loadLatest } = useSectionForm(resolver, toInput(round));
  const isReady = isReadOnly || (!!approved_at && !isDirty);

  const save = (markReady: boolean) =>
    form.handleSubmit(async ({ discussion }) => {
      try {
        const change = getDiscussionChange(discussion, findContent(round.content, 'group_discussion'));
        if (change) {
          const { rounds } = await saveContent.mutateAsync(change);
          form.reset(toInput(rounds.find(({ id }) => id === stepId) ?? { content: change }));
        }
        if (!markReady) return;
        await approve.mutateAsync(stepId);
        onContinue();
      } catch (error) {
        showSaveProblem(error, [], form.setError, campaign.jobs);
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
                <AiDiscussionFields base="discussion" />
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
