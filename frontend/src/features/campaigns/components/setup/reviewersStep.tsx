'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { SearchIcon, UsersIcon } from 'lucide-react';
import { useState } from 'react';
import { FormProvider, useFormState } from 'react-hook-form';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { OptionCard } from '@/components/optionCard';
import { TextInput } from '@/components/textInput';
import { TextLink } from '@/components/textLink';
import { FieldError } from '@/components/ui/field';
import { Skeleton } from '@/components/ui/skeleton';
import { Can } from '@/lib/rbac/can';

import { useReviewerOptions } from '../../api/hooks/useReviewerOptions';
import { useSetReviewers } from '../../api/hooks/useSetReviewers';
import { joinWords } from '../../display';
import { reviewersSchema, type ReviewersInput } from '../../schema';
import type { EditableCampaign, Person, ReviewerOption } from '../../types';
import { showSaveProblem } from './saveProblem';
import { useSetupNavigation } from './setupContext';
import { OutdatedNotice, StepFooter, StepIntro } from './setupParts';
import { useSectionForm } from './useSectionForm';

const resolver = zodResolver(reviewersSchema);
/** Fewer people are found faster by looking. */
const SEARCH_FROM = 9;

export function ReviewersStep({ campaign }: { campaign: EditableCampaign }) {
  const { goNext } = useSetupNavigation();
  const options = useReviewerOptions(campaign.id);

  return (
    <>
      <StepIntro title="Reviewers">
        Choose teammates who read the answers and rate candidates. You can change this at any time.
      </StepIntro>
      <AsyncContent
        data={options.data}
        error={options.error}
        onRetry={() => void options.refetch()}
        loadingLabel="Loading teammates…"
        skeleton={Array.from({ length: 4 }, (_, index) => (
          <Skeleton key={index} className="h-16 rounded-lg" />
        ))}
      >
        {({ items }) =>
          items.length ? (
            <ReviewersForm campaign={campaign} options={items} />
          ) : (
            <>
              <EmptyState
                icon={<UsersIcon />}
                title="Nobody can review yet"
                description="Give a teammate a role that lets them review candidates. Then choose them here."
                actions={
                  <Can permissions={['team.read']}>
                    <TextLink href="/organisation">Open your team</TextLink>
                  </Can>
                }
              />
              {campaign.status !== 'closed' && <StepFooter label="Continue" onContinue={goNext} hasSaveState={false} />}
            </>
          )
        }
      </AsyncContent>
    </>
  );
}

function ReviewersForm({ campaign, options }: { campaign: EditableCampaign; options: ReviewerOption[] }) {
  const { goNext } = useSetupNavigation();
  const setReviewers = useSetReviewers(campaign.id);
  const [search, setSearch] = useState('');

  // The API refuses the whole list when someone in it can no longer review, so such a person is left out.
  const toValues = (reviewers: readonly Person[]): ReviewersInput => ({
    user_ids: options.filter(({ id }) => reviewers.some((person) => person.id === id)).map(({ id }) => id),
  });
  const { form, isDirty, isSubmitting, isOutdated, loadLatest } = useSectionForm(
    resolver,
    toValues(campaign.setup.reviewers),
  );

  const isClosed = campaign.status === 'closed';
  const save = (isLeaving: boolean) =>
    form.handleSubmit(async ({ user_ids }) => {
      try {
        const saved = await setReviewers.mutateAsync(user_ids);
        if (saved.setup) form.reset(toValues(saved.setup.reviewers));
        if (isLeaving) goNext();
      } catch (error) {
        showSaveProblem(error, ['user_ids'], form.setError, campaign.jobs);
      }
    })();

  const word = search.trim().toLowerCase();
  const isShown = ({ name, roles }: ReviewerOption) =>
    [name, ...roles].some((text) => text.toLowerCase().includes(word));

  const continueOrSave = () => {
    if (isDirty) void save(!isClosed);
    else if (!isClosed) goNext();
  };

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
          <FormFields>
            <div className="flex flex-col gap-4">
              {options.length >= SEARCH_FROM && (
                <TextInput
                  type="search"
                  label="Search by name or role"
                  startIcon={<SearchIcon />}
                  value={search}
                  onValueChange={setSearch}
                />
              )}
              <fieldset className="flex min-w-0 flex-col gap-2">
                <legend className="sr-only">Reviewers</legend>
                {/* Hidden and not removed: a checkbox that leaves the page would lose its place in the form. */}
                {options.map((option) => (
                  <OptionCard
                    key={option.id}
                    value={option.id}
                    description={joinWords(option.roles)}
                    className={isShown(option) ? undefined : 'hidden'}
                    {...form.register('user_ids')}
                  >
                    {option.name}
                  </OptionCard>
                ))}
              </fieldset>
              {!options.some(isShown) && <p role="status">Nobody matches this search.</p>}
              <ListError />
              <FormError />
            </div>
          </FormFields>
        </form>
      </FormProvider>
      <StepFooter
        label={isClosed ? 'Save reviewers' : isDirty ? 'Save and continue' : 'Continue'}
        onContinue={continueOrSave}
        onSave={isClosed ? undefined : () => void save(false)}
        isBusy={isSubmitting}
        isDirty={isDirty}
      />
    </>
  );
}

function ListError() {
  const { errors } = useFormState<ReviewersInput>({ name: 'user_ids' });
  return <FieldError errors={[errors.user_ids]} />;
}
