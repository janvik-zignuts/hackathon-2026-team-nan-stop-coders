'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm, useFormState } from 'react-hook-form';

import { AsyncContent } from '@/components/asyncContent';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { Panel } from '@/components/panel';
import { FieldError } from '@/components/ui/field';
import { formatDay } from '@/lib/formatDate';
import { notify } from '@/lib/notify';

import { useRate } from '../../api/hooks/useRate';
import { useRatings } from '../../api/hooks/useRatings';
import { applyApiErrors } from '../../formErrors';
import { ratingsSchema, type RatingsInput } from '../../schema';
import type { Ratings } from '../../types';

const LEVELS = ['1', '2', '3', '4', '5'];

export function RatingsPanel({ applicationId }: { applicationId: string }) {
  const ratings = useRatings(applicationId);
  return (
    <Panel aria-labelledby="ratings-title">
      <h2 id="ratings-title">Ratings by your team</h2>
      <AsyncContent
        data={ratings.data}
        error={ratings.error}
        onRetry={() => void ratings.refetch()}
        loadingLabel="Loading the ratings…"
      >
        {(data) => (
          <>
            {data.marks_hidden && (
              <p>Rate first, then see the AI scores. This way they do not change what you think.</p>
            )}
            {data.can_rate && <RatingForm applicationId={applicationId} skills={data.skills} />}
            <RatingList ratings={data} />
          </>
        )}
      </AsyncContent>
    </Panel>
  );
}

function RatingList({ ratings }: { ratings: Ratings }) {
  if (!ratings.people.length) {
    return ratings.can_rate ? null : <p className="text-muted-foreground">Nobody has rated this person yet.</p>;
  }
  return (
    <ul className="flex flex-col gap-3">
      {ratings.people.map((person) => (
        <li key={person.user_id} className="flex flex-col gap-2 rounded-lg border p-4">
          <strong>
            {person.name ?? 'A former teammate'}
            <span className="block text-sm font-normal text-muted-foreground">{formatDay(person.rated_at)}</span>
          </strong>
          <ul className="flex flex-col gap-2">
            {person.ratings.map((rating) => {
              const skill = ratings.skills.find((item) => item.skill_id === rating.skill_id);
              return (
                <li key={rating.skill_id} className="wrap-break-word">
                  {skill?.name ?? 'Removed skill'}: <strong>{rating.value} of 5</strong>
                  {typeof skill?.ai_level === 'number' && (
                    <span className="text-muted-foreground"> (AI: {skill.ai_level} of 5)</span>
                  )}
                  {rating.note && <span className="block text-muted-foreground">{rating.note}</span>}
                </li>
              );
            })}
          </ul>
        </li>
      ))}
    </ul>
  );
}

function RatingForm({ applicationId, skills }: { applicationId: string; skills: Ratings['skills'] }) {
  const rate = useRate(applicationId);
  const form = useForm<RatingsInput>({
    resolver: zodResolver(ratingsSchema),
    mode: 'all',
    defaultValues: { ratings: skills.map((skill) => ({ skillId: skill.skill_id, value: '', note: '' })) },
  });

  const submit = async ({ ratings }: RatingsInput) => {
    try {
      await rate.mutateAsync(
        ratings.map(({ skillId, value, note }) => ({ skill_id: skillId, value: Number(value), note })),
      );
      notify.success('Your ratings are saved.');
    } catch (error) {
      applyApiErrors(error, {}, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <div className="flex flex-col gap-4">
            <p>1 is very weak, 5 is very strong. You can send your ratings once, and not change them later.</p>
            {skills.map((skill, index) => (
              <div key={skill.skill_id} className="flex flex-col gap-3 rounded-lg border p-4">
                <fieldset className="min-w-0">
                  <legend className="mb-2 font-bold wrap-break-word">{skill.name}</legend>
                  <div className="flex flex-wrap gap-2">
                    {LEVELS.map((level) => (
                      <label
                        key={level}
                        className="flex min-h-11 min-w-14 cursor-pointer items-center justify-center gap-2 rounded-lg border px-3 font-bold has-checked:border-primary has-checked:bg-secondary"
                      >
                        <input
                          type="radio"
                          value={level}
                          className="size-5 accent-primary"
                          {...form.register(`ratings.${index}.value`)}
                        />
                        {level}
                      </label>
                    ))}
                  </div>
                </fieldset>
                <ValueError index={index} />
                <TextAreaField<RatingsInput> name={`ratings.${index}.note`} label="Why" isOptional rows={2} />
              </div>
            ))}
            <FormError />
            <SubmitButton pendingLabel="Sending…" className="self-start max-sm:w-full">
              Send my ratings
            </SubmitButton>
          </div>
        </FormFields>
      </form>
    </FormProvider>
  );
}

function ValueError({ index }: { index: number }) {
  const { errors } = useFormState<RatingsInput>();
  return <FieldError errors={[errors.ratings?.[index]?.value]} />;
}
