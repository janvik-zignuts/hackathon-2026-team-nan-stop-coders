'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { CopyIcon } from 'lucide-react';
import { FormProvider, useForm, useWatch } from 'react-hook-form';

import { Chip } from '@/components/chip';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { OptionCard } from '@/components/optionCard';
import { Panel } from '@/components/panel';
import { SplitLayout } from '@/components/splitLayout';
import { Button } from '@/components/ui/button';
import { FieldError } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { discussionFields, discussionSchema, type DiscussionInput } from '../schema';
import type { DiscussionSetup } from '../types';
import { PeoplePicker } from './peoplePicker';
import { TurnPlan } from './turnPlan';

type DiscussionFormProps = {
  setup: DiscussionSetup;
  /** False hides the button that creates the discussion. */
  canCreate: boolean;
  onSuggestTopics: () => void;
  isSuggesting: boolean;
  onSubmit: (input: DiscussionInput) => Promise<unknown>;
};

export function DiscussionForm({ setup, canCreate, onSuggestTopics, isSuggesting, onSubmit }: DiscussionFormProps) {
  const { topics, people, chosenIds, scoringPoints } = setup;
  const form = useForm<DiscussionInput>({
    resolver: zodResolver(discussionSchema),
    defaultValues: { topicId: topics[0]?.id ?? '', candidateIds: chosenIds },
  });
  const [topicId, candidateIds] = useWatch({ control: form.control, name: ['topicId', 'candidateIds'] });
  const topic = topics.find(({ id }) => id === topicId);

  const submit = async (values: DiscussionInput) => {
    try {
      await onSubmit(values);
    } catch (error) {
      applyServerErrors(error, discussionFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <SplitLayout>
            <div className="flex min-w-0 flex-col gap-6">
              <fieldset className="flex min-w-0 flex-col gap-2">
                <legend className="mb-3">
                  <h2>Topic</h2>
                </legend>
                {topics.map(({ id, title, field, minutes }) => (
                  <OptionCard
                    key={id}
                    type="radio"
                    value={id}
                    description={
                      <span className="text-sm">
                        {field}, {minutes} min
                      </span>
                    }
                    {...form.register('topicId')}
                  >
                    <span className="text-lg">{title}</span>
                  </OptionCard>
                ))}
                <FieldError errors={[form.formState.errors.topicId]} />
              </fieldset>
              {canCreate && (
                <Button
                  type="button"
                  variant="outline"
                  className="self-start"
                  disabled={isSuggesting}
                  aria-busy={isSuggesting}
                  onClick={onSuggestTopics}
                >
                  {isSuggesting ? 'Finding topics…' : 'Suggest topics with AI'}
                </Button>
              )}
              <PeoplePicker people={people} />
            </div>

            <aside aria-label="How it runs" className="flex min-w-0 flex-col gap-4">
              {topic && <TurnPlan people={candidateIds.length} minutes={topic.minutes} />}
              <Panel aria-labelledby="scoring-title">
                <h2 id="scoring-title">Scored on the same {scoringPoints.length} points</h2>
                <ul className="flex flex-wrap gap-2">
                  {scoringPoints.map((point) => (
                    <li key={point}>
                      <Chip>{point}</Chip>
                    </li>
                  ))}
                </ul>
              </Panel>
              <FormError />
              {canCreate && (
                <SubmitButton pendingLabel="Creating the link…">
                  <CopyIcon aria-hidden />
                  Create and copy the link
                </SubmitButton>
              )}
            </aside>
          </SplitLayout>
        </FormFields>
      </form>
    </FormProvider>
  );
}
